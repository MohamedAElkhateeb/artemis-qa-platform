#!/usr/bin/env python3
"""Readiness gate (stages 6-7, Gate 1): requirement x document type readiness and test-case READY / BLOCKED.

Usage (from the project root; add --app <app> in a monorepo):
  check: python -I -B -X utf8 <skill>/scripts/readiness_check.py check [--catalog ID ...] [--tc ID ...] [--out-dir DIR]
  hash:  python -I -B -X utf8 <skill>/scripts/readiness_check.py hash ID [ID ...]

Inputs (all inside the project package, next to project.toml):
  index/sources.json  built by index_sources.py; must be current (every source file hash is re-checked)
  approvals.md        optional; the only place approvals live (templates/approvals.md)
  conflicts.md        optional; CF table (templates/conflicts.md)
  readiness.toml      optional; extra placeholder markers, per-test-case needs, NOT APPLICABLE with reason
                      (schemas/readiness.schema.json)

States of a requirement (per document type): READY, PARTIAL, MISSING, CONFLICTING,
OUTDATED/UNKNOWN APPROVAL, NOT APPLICABLE. A test case is READY only when every document type it needs is
READY or NOT APPLICABLE; otherwise BLOCKED with the reason. It needs the types of the requirement IDs it
cites, of the product decisions that cite those IDs, and of its readiness.toml `needs`. Unrelated
requirements never block it. `observed` sources and `steps-only` approvals never make a statement READY.
check writes <out-dir>/readiness.json and readiness-report.md (default <package>/readiness) - no timestamps.
Exit codes: 0 every selected test case READY | 1 some BLOCKED | 2 input problem (nothing is written).
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_profile  # noqa: E402
import index_sources  # noqa: E402

READINESS_VERSION = '1'
READY, PARTIAL, MISSING, CONFLICTING, UNAPPROVED, NA = (
    'READY', 'PARTIAL', 'MISSING', 'CONFLICTING', 'OUTDATED/UNKNOWN APPROVAL', 'NOT APPLICABLE')
STATES = (READY, PARTIAL, MISSING, CONFLICTING, UNAPPROVED, NA)
RANK = {READY: 0, NA: 0, UNAPPROVED: 1, PARTIAL: 2, CONFLICTING: 3, MISSING: 4}
KINDS = ('business_logic', 'user_flow', 'decisions', 'api', 'other')
CORE_MARKERS = ('TBD', 'TBC', 'TODO', 'to be decided', 'to be confirmed', 'to be defined')
SCOPES = ('requirement', 'steps-only')
SCHEMA = os.path.join(HERE, '..', 'schemas', 'readiness.schema.json')
ID_CELL = re.compile(r'^[A-Za-z][A-Za-z0-9_.-]*$')


class InputError(Exception):
    def __init__(self, problems):
        super().__init__('\n'.join(problems))
        self.problems = problems


# ---------------------------------------------------------------- inputs
def package_dir(profile):
    return os.path.dirname(profile['_path'])


def load_index(path, profile, root):
    if not os.path.isfile(path):
        raise InputError([f'no source index at {path}; build it with index_sources.py --out {path}'])
    with open(path, encoding='utf-8') as f:
        idx = json.load(f)
    problems = []
    if idx.get('index_version') != index_sources.INDEX_VERSION:
        problems.append(f'index version {idx.get("index_version")} != {index_sources.INDEX_VERSION}')
    src = profile.get('sources', {})
    for kind in ('docs', 'catalogs'):
        want = [(i['id'], i['path']) for i in src.get(kind, [])]
        have = [(e['id'], e['path']) for e in idx.get(kind, [])]
        if want != have:
            problems.append(f'index {kind} {have} differ from the profile {want}')
        for e in idx.get(kind, []):
            for f in e['files']:
                full = os.path.join(root, f['path'])
                if not os.path.isfile(full):
                    problems.append(f'{f["path"]} is in the index but missing on disk')
                    continue
                with open(full, encoding='utf-8-sig', errors='replace') as fh:
                    if index_sources.sha(fh.read()) != f['sha256']:
                        problems.append(f'{f["path"]} changed after the index was built')
    if idx.get('missing'):
        problems.append(f'the index lists missing sources {idx["missing"]}')
    if problems:
        raise InputError(problems + ['rebuild the index with index_sources.py, then run again'])
    return idx


def parse_table(path, first_header):
    """[(line number, {lower-case header: cell})] of the first Markdown table whose first header cell matches."""
    if not os.path.isfile(path):
        return []
    with open(path, encoding='utf-8-sig') as f:
        lines = f.read().splitlines()
    rows, header = [], None
    for n, line in enumerate(lines, 1):
        s = line.strip()
        if not s.startswith('|'):
            if header is not None:
                break
            continue
        cells = [c.strip() for c in s.strip('|').split('|')]
        if header is None:
            if cells and cells[0].lower() == first_header.lower():
                header = [c.lower() for c in cells]
            continue
        if all(re.fullmatch(r':?-{3,}:?', c) for c in cells):
            continue
        rows.append((n, dict(zip(header, cells + [''] * (len(header) - len(cells))))))
    return rows


def definitions(idx):
    """requirement ID -> [definition] from the doc sources (only where the ID is defined, not just cited)."""
    defs = {}
    for e in idx['docs']:
        for f in e['files']:
            for ident, v in f['ids'].items():
                if v['defined_at'] is not None:
                    defs.setdefault(ident, []).append({'source': e['id'], 'kind': e.get('kind', 'other'), 'path': f['path'],
                                                       'statement': v['statement'], 'hash': v['statement_sha256'][:12],
                                                       'status_hint': e.get('status_hint', 'unknown'), 'refs': v['refs']})
    return defs


def load_approvals(pkg, defs):
    path = os.path.join(pkg, 'approvals.md')
    out, problems = {}, []
    for n, row in parse_table(path, 'Statement ID'):
        where = f'approvals.md:{n}'
        sid = row.get('statement id', '')
        if not ID_CELL.match(sid) or sid not in defs:
            problems.append(f'{where}: {sid!r} is not one statement ID defined in the index '
                            '(one ID per row; "all", ranges and lists are not accepted)')
            continue
        if row.get('source') not in {d['source'] for d in defs[sid]}:
            problems.append(f'{where}: source {row.get("source")!r} does not define {sid}')
        if row.get('scope') not in SCOPES:
            problems.append(f'{where}: scope {row.get("scope")!r} is not one of {SCOPES}')
        if not row.get('approver'):
            problems.append(f'{where}: approver is empty')
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', row.get('date', '')):
            problems.append(f'{where}: date must be YYYY-MM-DD')
        if not re.fullmatch(r'[0-9a-f]{12}', row.get('hash', '')):
            problems.append(f'{where}: hash must be the 12-character statement hash (readiness_check.py hash {sid})')
        out.setdefault(sid, []).append(row)
    if problems:
        raise InputError(problems)
    return out


def load_conflicts(pkg, defs):
    path = os.path.join(pkg, 'conflicts.md')
    out, problems = [], []
    for n, row in parse_table(path, 'CF-ID'):
        where = f'conflicts.md:{n}'
        cf = row.get('cf-id', '')
        ids = [i for i in re.split(r'[,\s]+', row.get('requirement ids', '')) if i]
        if not re.fullmatch(r'CF-\d{2,3}', cf):
            problems.append(f'{where}: CF-ID {cf!r} must look like CF-01')
        unknown = [i for i in ids if i not in defs]
        if not ids or unknown:
            problems.append(f'{where}: requirement IDs {unknown or "(none)"} are not defined in the index')
        status = row.get('status', '')
        if status not in ('open', 'resolved'):
            problems.append(f'{where}: status must be open or resolved')
        by = row.get('resolved by', '')
        if status == 'resolved' and (by not in defs or all(d['kind'] != 'decisions' for d in defs[by])):
            problems.append(f'{where}: resolved needs "Resolved by" = a decision statement ID from the index')
        out.append({'id': cf, 'ids': ids, 'status': status, 'resolved_by': by})
    if problems:
        raise InputError(problems)
    return out


def load_settings(pkg):
    path = os.path.join(pkg, 'readiness.toml')
    if not os.path.isfile(path):
        return {'schema_version': 1}
    try:
        with open(path, 'rb') as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise InputError([f'readiness.toml: TOML syntax error: {e}'])
    with open(SCHEMA, encoding='utf-8') as f:
        schema = json.load(f)
    problems = []
    qa_profile._validate(data, schema, '', problems)
    for i, na in enumerate(data.get('not_applicable', []) if isinstance(data.get('not_applicable'), list) else []):
        if isinstance(na, dict) and isinstance(na.get('reason'), str) and not na['reason'].strip():
            problems.append(f'not_applicable[{i}].reason: NOT APPLICABLE needs a written reason')
    if problems:
        raise InputError([f'readiness.toml: {p}' for p in problems])
    return data


# ---------------------------------------------------------------- evaluation
class Gate:
    def __init__(self, root, idx, approvals, conflicts, settings):
        self.root, self.idx = root, idx
        self.defs = definitions(idx)
        self.approvals, self.conflicts, self.settings = approvals, conflicts, settings
        self.markers = list(CORE_MARKERS) + list(settings.get('partial_markers', []))
        self.marker_rx = re.compile(r'(?i)(?<![A-Za-z])(' + '|'.join(re.escape(m) for m in self.markers) + r')(?![A-Za-z])')
        self.kind_of_pattern = [(re.compile(p), e.get('kind', 'other')) for e in idx['docs'] for p in e['patterns']]
        self.kinds_present = {e.get('kind', 'other') for e in idx['docs'] if e['files']}
        self._lines, self._memo = {}, {}

    def text(self, path, start, end):
        if path not in self._lines:
            with open(os.path.join(self.root, path), encoding='utf-8-sig', errors='replace') as f:
                self._lines[path] = f.read().splitlines()
        return '\n'.join(self._lines[path][start - 1:end])

    def kind_of(self, ident):
        if ident in self.defs:
            return self.defs[ident][0]['kind']
        return next((k for rx, k in self.kind_of_pattern if rx.fullmatch(ident)), 'other')

    def is_requirement(self, ident):
        return any(rx.fullmatch(ident) for rx, _ in self.kind_of_pattern)

    def requirement(self, ident, depth=0):
        """(state, detail) of one requirement ID."""
        if ident in self._memo:
            return self._memo[ident]
        if ident not in self.defs:
            res = (MISSING, 'cited but defined in no registered source')
        elif len({(d['source'], d['path']) for d in self.defs[ident]}) > 1:
            res = (CONFLICTING, 'defined in more than one place: ' + ', '.join(sorted({d['path'] for d in self.defs[ident]})))
        else:
            res = self._evaluate(ident, self.defs[ident][0], depth)
        self._memo[ident] = res
        return res

    def _evaluate(self, ident, d, depth):
        for cf in self.conflicts:
            if ident not in cf['ids']:
                continue
            if cf['status'] == 'open':
                return CONFLICTING, f'{cf["id"]} is open'
            by = self.requirement(cf['resolved_by'], depth + 1)[0] if depth < 5 else MISSING
            if by != READY:
                return CONFLICTING, f'{cf["id"]} resolution {cf["resolved_by"]} is not READY'
        m = self.marker_rx.search(self.text(d['path'], *d['statement']))
        if m:
            return PARTIAL, f'placeholder "{m.group(1)}" in the statement'
        rows = sorted((r for r in self.approvals.get(ident, []) if r['scope'] == 'requirement'), key=lambda r: r['date'])
        if not rows:
            why = 'no approval record'
            if any(r['scope'] == 'steps-only' for r in self.approvals.get(ident, [])):
                why += ' (approved for steps only)'
            if d['status_hint'] == 'observed':
                why += ' (observed source: steps only)'
            return UNAPPROVED, why
        last = rows[-1]
        if last['hash'] != d['hash']:
            return UNAPPROVED, f'outdated: approved hash {last["hash"]}, current {d["hash"]}'
        return READY, f'approved by {last["approver"]} on {last["date"]}'

    def related_decisions(self, ident):
        return sorted(i for i, ds in self.defs.items() for d in ds if d['kind'] == 'decisions' and ident in d['refs'])

    def test_case(self, tc, refs):
        cited = sorted({r for r in refs if self.is_requirement(r)})
        via = {}
        for r in cited:
            for dec in self.related_decisions(r):
                if dec not in cited:
                    via.setdefault(dec, []).append(r)
        needed = {}
        for r in cited + sorted(via):
            needed.setdefault(self.kind_of(r), []).append(r)
        extra = self.settings.get('needs', {}).get(tc, [])
        na = {x['kind']: x['reason'] for x in self.settings.get('not_applicable', []) if x['test_case'] == tc}
        kinds = {}
        for kind in sorted(set(needed) | set(extra) | set(na)):
            ids = needed.get(kind, [])
            if kind in na:
                if ids:
                    raise InputError([f'readiness.toml: {tc} cites {", ".join(ids)} ({kind}); it cannot be NOT APPLICABLE'])
                kinds[kind] = {'state': NA, 'detail': na[kind], 'ids': []}
                continue
            if not ids:
                why = f'needs a {kind} statement but cites none' if kind in self.kinds_present else f'no {kind} source is registered'
                kinds[kind] = {'state': MISSING, 'detail': why, 'ids': []}
                continue
            states = {i: self.requirement(i) for i in ids}
            worst = max(states.values(), key=lambda s: RANK[s[0]])[0]
            bad = [f'{i} {s}' + (f' (via {", ".join(via[i])})' if i in via else '') + f': {why}'
                   for i, (s, why) in states.items() if s != READY]
            kinds[kind] = {'state': worst, 'detail': '; '.join(bad), 'ids': ids}
        reasons = [f'{k}: {v["state"]}' + (f' - {v["detail"]}' if v['detail'] and v['state'] != NA else '')
                   for k, v in kinds.items() if v['state'] not in (READY, NA)]
        if not cited:
            reasons.insert(0, 'cites no requirement ID (no approved source, no expected result)')
        return {'readiness': 'BLOCKED' if reasons else 'READY', 'cites': cited, 'via_decisions': via,
                'document_types': kinds, 'reasons': reasons}


def collect_tcs(idx, catalogs, tcs):
    known = [e['id'] for e in idx['catalogs']]
    bad = [c for c in catalogs or [] if c not in known]
    if bad:
        raise InputError([f'unknown catalog id(s) {bad}; the profile has {known}'])
    out = {}
    for e in idx['catalogs']:
        if catalogs and e['id'] not in catalogs:
            continue
        for f in e['files']:
            for ident, v in f['ids'].items():
                if v['defined_at'] is not None and (not tcs or ident in tcs):
                    out[ident] = {'catalog': e['id'], 'path': f['path'], 'statement': v['statement'], 'refs': v['refs']}
    missing = [t for t in tcs or [] if t not in out]
    if missing:
        raise InputError([f'test case(s) {missing} are not defined in the selected catalogs'])
    return dict(sorted(out.items()))


def questions(gate, results):
    """One focused question per blocking item (N7), ordered by how many test cases need it; `unblocks_alone` counts
    the test cases for which it is the only remaining blocker."""
    blocks = {}
    for tc, r in results.items():
        for kind, v in r['document_types'].items():
            if v['state'] in (READY, NA):
                continue
            if not v['ids']:
                blocks.setdefault(('kind', kind, v['detail']), set()).add(tc)
            for i in v['ids']:
                if gate.requirement(i)[0] != READY:
                    blocks.setdefault(('id', i, ''), set()).add(tc)
        if not r['cites']:
            blocks.setdefault(('none', '', ''), set()).add(tc)
    out = []
    for (what, key, detail), tcs in blocks.items():
        if what == 'none':
            q = 'These test cases cite no requirement ID: which approved statement does each check?'
        elif what == 'kind':
            q = f'{detail}: provide the {key} statement, or record NOT APPLICABLE with a written reason.'
        else:
            state, why = gate.requirement(key)
            d = gate.defs.get(key, [{}])[0]
            q = {MISSING: f'{key} is cited but defined nowhere: which document defines it?',
                 CONFLICTING: f'{key} is in a conflict ({why}): which approved product decision settles it?',
                 PARTIAL: f'{key} is incomplete ({why}): what is the final text?',
                 }.get(state, f'Approve {key} ({d.get("source")}, {d.get("path")}:{d.get("statement", [0])[0]}, hash {d.get("hash")}) '
                              f'as a requirement? ({why})')
        alone = sorted(t for t in tcs if sum(t in other for other in blocks.values()) == 1)
        out.append({'question': q, 'item': key or what, 'needed_by': sorted(tcs), 'unblocks_alone': alone})
    return sorted(out, key=lambda q: (-len(q['needed_by']), -len(q['unblocks_alone']), q['item']))


def run_check(profile, root, index_path, catalogs=None, tcs=None):
    pkg = package_dir(profile)
    idx = load_index(index_path, profile, root)
    defs = definitions(idx)
    gate = Gate(root, idx, load_approvals(pkg, defs), load_conflicts(pkg, defs), load_settings(pkg))
    cases = collect_tcs(idx, catalogs, tcs)
    results = {tc: {'catalog': c['catalog'], **gate.test_case(tc, c['refs'])} for tc, c in cases.items()}
    reqs = sorted({i for r in results.values() for v in r['document_types'].values() for i in v['ids']})
    req_rows = {i: {'source': gate.defs[i][0]['source'] if i in gate.defs else None, 'kind': gate.kind_of(i),
                    'state': gate.requirement(i)[0], 'detail': gate.requirement(i)[1],
                    'blocks': sorted(t for t, r in results.items() if i in sum((v['ids'] for v in r['document_types'].values()), [])
                                     and r['readiness'] == 'BLOCKED')} for i in reqs}
    return {'readiness_version': READINESS_VERSION, 'index_version': idx['index_version'],
            'scope': {'catalogs': catalogs or [e['id'] for e in idx['catalogs']], 'test_cases': tcs or 'all'},
            'summary': {'test_cases': len(results), 'READY': sum(r['readiness'] == 'READY' for r in results.values()),
                        'BLOCKED': sum(r['readiness'] == 'BLOCKED' for r in results.values()),
                        'requirements': {s: sum(v['state'] == s for v in req_rows.values()) for s in STATES if s != NA},
                        'not_applicable': sum(v['state'] == NA for r in results.values() for v in r['document_types'].values())},
            'questions': questions(gate, results), 'requirements': req_rows, 'test_cases': results}


def to_md(rep, title):
    s = rep['summary']
    out = [f'# Readiness report - {title}', '',
           f'Readiness version {rep["readiness_version"]}, index version {rep["index_version"]}. '
           f'Scope: catalogs {", ".join(rep["scope"]["catalogs"])}; test cases {rep["scope"]["test_cases"]}.', '',
           '## Summary', '', '| Item | Count |', '|---|---|',
           f'| Test cases | {s["test_cases"]} |', f'| READY | {s["READY"]} |', f'| BLOCKED | {s["BLOCKED"]} |']
    out += [f'| Requirements {k} | {v} |' for k, v in s['requirements'].items()]
    out += [f'| Document types NOT APPLICABLE | {s["not_applicable"]} |', '',
            '## Questions (ordered by the number of test cases that need the answer)', '',
            '"Needed by" = blocked test cases that wait for this item; "alone" = of those, the ones it fully unblocks.', '']
    for n, q in enumerate(rep['questions'], 1):
        tcs = q['needed_by']
        out.append(f'{n}. {q["question"]} Needed by {len(tcs)} (alone unblocks {len(q["unblocks_alone"])}): '
                   f'{", ".join(tcs[:10])}' + (' ...' if len(tcs) > 10 else ''))
    out += ['' if rep['questions'] else '- none', '', '## Test cases', '',
            '| Test case | Catalog | Readiness | Document types | Reason |', '|---|---|---|---|---|']
    for tc, r in rep['test_cases'].items():
        kinds = ', '.join(f'{k} {v["state"]}' for k, v in r['document_types'].items()) or '-'
        out.append(f'| {tc} | {r["catalog"]} | {r["readiness"]} | {kinds} | {"; ".join(r["reasons"]).replace("|", "/") or "-"} |')
    out += ['', '## Requirements cited', '', '| ID | Source | Type | State | Detail | Blocks |', '|---|---|---|---|---|---|']
    for i, v in rep['requirements'].items():
        out.append(f'| {i} | {v["source"] or "-"} | {v["kind"]} | {v["state"]} | {v["detail"].replace("|", "/")} | {len(v["blocks"])} |')
    return '\n'.join(out) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description='Readiness gate (Gate 1)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('check')
    c.add_argument('--catalog', action='append', help='catalog id from the profile (scope); repeatable')
    c.add_argument('--tc', action='append', help='test case id; repeatable')
    c.add_argument('--out-dir')
    h = sub.add_parser('hash')
    h.add_argument('ids', nargs='+')
    for p in (c, h):
        p.add_argument('--index', help='default: <package>/index/sources.json')
        qa_profile.add_profile_args(p)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        profile = qa_profile.profile_from_args(a)
        index_path = a.index or os.path.join(package_dir(profile), 'index', 'sources.json')
        if a.cmd == 'hash':
            idx = load_index(index_path, profile, a.root)
            defs = definitions(idx)
            missing = 0
            for i in a.ids:
                if i not in defs:
                    print(f'{i}: not defined in the index')
                    missing += 1
                for d in defs.get(i, []):
                    print(f'{i}  source {d["source"]}  {d["path"]}:{d["statement"][0]}-{d["statement"][1]}  hash {d["hash"]}')
            return 1 if missing else 0
        rep = run_check(profile, a.root, index_path, a.catalog, a.tc)
    except qa_profile.ProfileError as e:
        print('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in e.problems), file=sys.stderr)
        return 2
    except InputError as e:
        print('ERROR: readiness input problem (nothing written):\n' + '\n'.join(f'  - {p}' for p in e.problems), file=sys.stderr)
        return 2
    out_dir = a.out_dir or os.path.join(package_dir(profile), 'readiness')
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, 'readiness.json'), 'w', encoding='utf-8') as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)
        f.write('\n')
    with open(os.path.join(out_dir, 'readiness-report.md'), 'w', encoding='utf-8') as f:
        f.write(to_md(rep, profile['project']['display_name']))
    s = rep['summary']
    print(f'test cases {s["test_cases"]}: READY {s["READY"]}, BLOCKED {s["BLOCKED"]}; requirements '
          + ', '.join(f'{k} {v}' for k, v in s['requirements'].items()) + f'; NOT APPLICABLE {s["not_applicable"]}')
    for q in rep['questions'][:3]:
        print(f'Q (needed by {len(q["needed_by"])}, alone unblocks {len(q["unblocks_alone"])}): {q["question"]}')
    print(f'report: {os.path.join(out_dir, "readiness-report.md")}')
    return 0 if s['BLOCKED'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
