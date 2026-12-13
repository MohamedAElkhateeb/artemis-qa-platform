#!/usr/bin/env python3
"""Lint a test-case catalog (stage 11-12): structure, traceability, and expected results from approved sources only.

Usage (from the project root; add --app <app> in a monorepo):
  generated: python -I -B -X utf8 <skill>/scripts/catalog_lint.py [FILE.md ...]   (default: <package>/<catalog.dir>/*.md)
  existing:  python -I -B -X utf8 <skill>/scripts/catalog_lint.py --existing <catalog id> [--existing ...] [--out FILE]

Generated catalog (templates/catalog-feature.md, fields in schemas/catalog.schema.json): every case is a
`### <PREFIX>-TC-NNN — <title>` heading with a `| Field | Value |` table. Errors:
  unknown / missing field; bad ID or duplicate; a ready or blocked case without requirements or expected sources;
  an expected source that is not among its requirements or not defined in the index; an expected source from an
  `observed` source (OBSERVED never gives an expected result); code references in the expected result;
  status `ready` while an expected source is not READY in the readiness gate.
Existing catalog (registered read-only in the profile): a report only, nothing is changed - cases, duplicates,
cases without a field table, cases citing no requirement ID, expected-result fields that mention code (to review:
often a note on the current implementation) and expected-result fields citing IDs of `observed` sources. Exit 0 unless the catalog cannot be read.
Exit codes: 0 clean | 1 problems | 2 input problem.
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_profile  # noqa: E402
import index_sources  # noqa: E402
import readiness_check as rc  # noqa: E402

SCHEMA = os.path.join(HERE, '..', 'schemas', 'catalog.schema.json')
TC_HEAD = re.compile(r'^#{2,6}\s+(\S+)\s+[—-]+\s+(.+?)\s*$')
CODE_REF = re.compile(r'\.dart\b|\bcode:|\.kt\b|\.swift\b|\.java\b')
LINT_VERSION = '1'


def field_key(name):
    return re.sub(r'[^a-z0-9]+', '_', name.strip().lower()).strip('_')


def split_ids(cell):
    return [x for x in re.split(r'[,\s]+', cell.strip()) if x and x != '-']


def parse_cases(path):
    """[(line, ID, title, {field: value} or None)] for every TC heading; the table is the first one after the heading."""
    with open(path, encoding='utf-8-sig') as f:
        lines = f.read().splitlines()
    out = []
    for n, line in enumerate(lines):
        m = TC_HEAD.match(line)
        if not m:
            continue
        fields, k = None, n + 1
        while k < len(lines) and not lines[k].strip():
            k += 1
        if k < len(lines) and lines[k].lstrip().startswith('|'):
            fields = {}
            for row in lines[k:]:
                if not row.lstrip().startswith('|'):
                    break
                cells = [c.strip() for c in row.strip().strip('|').split('|')]
                if len(cells) < 2 or all(re.fullmatch(r':?-{3,}:?', c) for c in cells) or cells[0].lower() == 'field':
                    continue
                fields[field_key(cells[0])] = '|'.join(cells[1:]).strip()
        out.append((n + 1, m.group(1), m.group(2), fields))
    return out


class Context:
    def __init__(self, profile, root, index_path):
        self.profile, self.root = profile, root
        self.pkg = rc.package_dir(profile)
        self.idx = rc.load_index(index_path, profile, root)
        self.defs = rc.definitions(self.idx)
        self.gate = rc.Gate(root, self.idx, rc.load_approvals(self.pkg, self.defs), rc.load_conflicts(self.pkg, self.defs),
                            rc.load_settings(self.pkg))
        self.observed_rx = [re.compile(p) for e in self.idx['docs'] if e.get('status_hint') == 'observed' for p in e['patterns']]

    def observed(self, ident):
        if ident in self.defs:
            return all(d['status_hint'] == 'observed' for d in self.defs[ident])
        return any(rx.fullmatch(ident) for rx in self.observed_rx)


def lint_generated(ctx, path, schema, prefix):
    problems, seen, counts = [], {}, {'proposed': 0, 'ready': 0, 'blocked': 0}
    rel = os.path.relpath(path, ctx.root).replace('\\', '/')
    id_rx = re.compile(rf'^{re.escape(prefix)}-TC-\d{{3}}$')
    cases = parse_cases(path)
    if not cases:
        problems.append(f'{rel}: no test case headings (### {prefix}-TC-001 — Title)')
    for n, tc, _title, fields in cases:
        where = f'{rel}:{n} {tc}'
        if not id_rx.match(tc):
            problems.append(f'{where}: ID must look like {prefix}-TC-001')
        if tc in seen:
            problems.append(f'{where}: duplicate of line {seen[tc]}')
        seen.setdefault(tc, n)
        if fields is None:
            problems.append(f'{where}: no | Field | Value | table under the heading')
            continue
        found = []
        qa_profile._validate(fields, schema, '', found)
        problems += [f'{where}: {p}' for p in found]
        status = fields.get('status')
        if status in counts:
            counts[status] += 1
        reqs, exp = split_ids(fields.get('requirements', '')), split_ids(fields.get('expected_sources', ''))
        if status in ('ready', 'blocked'):
            if not reqs:
                problems.append(f'{where}: a {status} case cites no requirement (only `proposed` may)')
            if not exp:
                problems.append(f'{where}: a {status} case names no expected source')
        for r in reqs:
            if r not in ctx.defs:
                problems.append(f'{where}: requirement {r} is not defined in the index')
        for e in exp:
            if e not in reqs:
                problems.append(f'{where}: expected source {e} is not among its requirements')
            if ctx.observed(e):
                problems.append(f'{where}: expected source {e} is OBSERVED; an expected result never comes from observed content')
            elif status == 'ready' and e in ctx.defs:
                state, why = ctx.gate.requirement(e)
                if state != rc.READY:
                    problems.append(f'{where}: status ready but {e} is {state} ({why}); use blocked')
        if CODE_REF.search(fields.get('expected_result', '')):
            problems.append(f'{where}: the expected result cites code; code is never an expected result')
    return problems, len(cases), counts


def report_existing(ctx, cat_id):
    entry = next((e for e in ctx.idx['catalogs'] if e['id'] == cat_id), None)
    if entry is None:
        raise rc.InputError([f'unknown catalog id {cat_id!r}; the profile has {[e["id"] for e in ctx.idx["catalogs"]]}'])
    rep = {'catalog': cat_id, 'files': [], 'cases': 0, 'duplicates': [], 'no_field_table': [], 'cites_no_requirement': [],
           'expected_cites_code': [], 'expected_cites_observed': [], 'no_expected_field': []}
    tc_rx = [re.compile(p) for p in entry['patterns']]
    for f in entry['files']:
        rep['files'].append(f['path'])
        seen = set()
        for _n, tc, _t, fields in parse_cases(os.path.join(ctx.root, f['path'])):
            if not any(rx.fullmatch(tc) for rx in tc_rx):
                continue
            rep['cases'] += 1
            if tc in seen:
                rep['duplicates'].append(tc)
            seen.add(tc)
            refs = f['ids'].get(tc, {}).get('refs', [])
            if not [r for r in refs if ctx.gate.is_requirement(r)]:
                rep['cites_no_requirement'].append(tc)
            if fields is None:
                rep['no_field_table'].append(tc)
                continue
            exp = next((v for k, v in fields.items() if k.startswith('expected') and 'status' not in k), None)
            if exp is None:
                rep['no_expected_field'].append(tc)
                continue
            if CODE_REF.search(exp):
                rep['expected_cites_code'].append(tc)
            obs = sorted(i for i in index_sources.find_ids([rx for rx, _ in ctx.gate.kind_of_pattern], exp)
                         if ctx.observed(i))
            if obs:
                rep['expected_cites_observed'].append(f'{tc} ({", ".join(obs)})')
        # Cases the index defines in this file without a `### ID — title` heading (for example one table row
        # per case) are still cases: count them and flag them, never drop them silently.
        for tc, info in sorted(f['ids'].items()):
            if tc in seen or not info.get('defined_at') or not any(rx.fullmatch(tc) for rx in tc_rx):
                continue
            seen.add(tc)
            rep['cases'] += 1
            rep['no_field_table'].append(tc)
            if not [r for r in info.get('refs', []) if ctx.gate.is_requirement(r)]:
                rep['cites_no_requirement'].append(tc)
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description='Lint a test-case catalog')
    ap.add_argument('files', nargs='*')
    ap.add_argument('--existing', action='append', metavar='CATALOG_ID')
    ap.add_argument('--index', help='default: <package>/index/sources.json')
    ap.add_argument('--out', help='existing mode: write the report as JSON')
    qa_profile.add_profile_args(ap)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        profile = qa_profile.profile_from_args(a)
        pkg = rc.package_dir(profile)
        ctx = Context(profile, a.root, a.index or os.path.join(pkg, 'index', 'sources.json'))
        if a.existing:
            reps = [report_existing(ctx, c) for c in a.existing]
            for r in reps:
                print(f'catalog {r["catalog"]} (read-only): {r["cases"]} cases; duplicates {len(r["duplicates"])}; '
                      f'no field table {len(r["no_field_table"])}; no expected field {len(r["no_expected_field"])}; '
                      f'cites no requirement {len(r["cites_no_requirement"])}; expected field mentions code (review) {len(r["expected_cites_code"])}; '
                      f'expected cites observed IDs {len(r["expected_cites_observed"])}')
            if a.out:
                os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
                with open(a.out, 'w', encoding='utf-8') as f:
                    json.dump(reps, f, indent=1, ensure_ascii=False)
                    f.write('\n')
            return 0
        cat = profile.get('catalog', {})
        prefix = cat.get('id_prefix')
        if not prefix:
            raise rc.InputError(['the profile has no catalog.id_prefix (needed for generated catalogs)'])
        files = a.files or sorted(glob.glob(os.path.join(pkg, cat.get('dir', 'catalog'), '*.md')))
        if not files:
            raise rc.InputError(['no catalog files given and none in the catalog folder'])
        with open(SCHEMA, encoding='utf-8') as f:
            schema = json.load(f)
    except qa_profile.ProfileError as e:
        print('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in e.problems), file=sys.stderr)
        return 2
    except rc.InputError as e:
        print('ERROR: ' + '\n'.join(e.problems), file=sys.stderr)
        return 2
    total = []
    for path in files:
        if not os.path.isfile(path):
            print(f'ERROR: catalog file not found: {path}', file=sys.stderr)
            return 2
        problems, n, counts = lint_generated(ctx, path, schema, prefix)
        total += problems
        print(f'{path}: {n} cases (' + ', '.join(f'{k} {v}' for k, v in counts.items()) + ')'
              + (f'; {len(problems)} problem(s)' if problems else '; clean'))
    for p in total:
        print(f'  - {p}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
