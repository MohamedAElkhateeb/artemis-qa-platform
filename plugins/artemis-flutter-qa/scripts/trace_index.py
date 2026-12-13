#!/usr/bin/env python3
"""Traceability, coverage and test-case review (stages 12-13, N4, Gate 3).

Usage (from the project root; add --app <app> in a monorepo):
  python -I -B -X utf8 <skill>/scripts/trace_index.py [--catalog ID ...] [--requirements-from DOC_ID ...] [--out-dir DIR]

Scope: --catalog selects the catalogs (for example one feature, another, or both: repeat it; default all).
--requirements-from selects the requirement sources that must be covered (default: every doc source of
kind business_logic, user_flow or api; decisions and `other` sources are not coverage targets).
Builds, from the current source index only (no document is re-read):
  trace: requirement -> test cases citing it, test case -> requirements it cites;
  review: each test case is TRACEABLE, UNTRACEABLE (cites no requirement) or BROKEN REFERENCE (cites an
    ID defined nowhere), with its readiness (READY / BLOCKED from the readiness gate);
  coverage: each in-scope requirement is COVERED, or EXPLAINED by a row of <package>/coverage.md
    (decision not-covered / covered-elsewhere / out-of-scope, with a mandatory reason and who decided),
    or a GAP.
Writes <out-dir>/trace.json and coverage-report.md (default <package>/review), deterministic.
Exit codes: 0 no gap, no untraceable case, no broken reference | 1 any of those | 2 input problem.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_profile  # noqa: E402
import readiness_check as rc  # noqa: E402

TRACE_VERSION = '1'
TARGET_KINDS = ('business_logic', 'user_flow', 'api')
DECISIONS = ('not-covered', 'covered-elsewhere', 'out-of-scope')


def load_coverage(pkg, defs):
    out, problems = {}, []
    for n, row in rc.parse_table(os.path.join(pkg, 'coverage.md'), 'Requirement ID'):
        where = f'coverage.md:{n}'
        rid = row.get('requirement id', '')
        if rid not in defs:
            problems.append(f'{where}: {rid!r} is not one requirement ID defined in the index')
        if row.get('decision') not in DECISIONS:
            problems.append(f'{where}: decision must be one of {DECISIONS}')
        if not row.get('reason', '').strip():
            problems.append(f'{where}: the reason is mandatory')
        if not row.get('decided by', '').strip():
            problems.append(f'{where}: "Decided by" is mandatory')
        out[rid] = row
    if problems:
        raise rc.InputError(problems)
    return out


def build(profile, root, index_path, catalogs=None, req_sources=None):
    pkg = rc.package_dir(profile)
    idx = rc.load_index(index_path, profile, root)
    defs = rc.definitions(idx)
    gate = rc.Gate(root, idx, rc.load_approvals(pkg, defs), rc.load_conflicts(pkg, defs), rc.load_settings(pkg))
    docs = {e['id']: e for e in idx['docs']}
    bad = [d for d in req_sources or [] if d not in docs]
    if bad:
        raise rc.InputError([f'unknown doc source id(s) {bad}; the profile has {sorted(docs)}'])
    sources = req_sources or [d for d, e in docs.items() if e.get('kind') in TARGET_KINDS]
    cases = rc.collect_tcs(idx, catalogs, None)
    coverage = load_coverage(pkg, defs)
    targets = sorted({i for d in sources for f in docs[d]['files'] for i, v in f['ids'].items() if v['defined_at'] is not None})
    req_to_tc = {r: [] for r in targets}
    review = {}
    for tc, c in cases.items():
        cited = sorted(r for r in c['refs'] if gate.is_requirement(r))
        broken = [r for r in cited if r not in defs]
        for r in cited:
            if r in req_to_tc:
                req_to_tc[r].append(tc)
        cls = 'BROKEN REFERENCE' if broken else ('UNTRACEABLE' if not cited else 'TRACEABLE')
        reason = (f'cites {", ".join(broken)}, defined nowhere' if broken
                  else 'cites no requirement ID' if not cited else '')
        review[tc] = {'catalog': c['catalog'], 'class': cls, 'reason': reason, 'requirements': cited,
                      'readiness': gate.test_case(tc, c['refs'])['readiness']}
    cov = {}
    for r in targets:
        if req_to_tc[r]:
            cov[r] = {'state': 'COVERED', 'test_cases': req_to_tc[r]}
        elif r in coverage:
            row = coverage[r]
            cov[r] = {'state': 'EXPLAINED', 'decision': row['decision'], 'reason': row['reason'], 'decided_by': row['decided by']}
        else:
            cov[r] = {'state': 'GAP', 'reason': 'no test case cites it and coverage.md has no decision'}
    count = lambda d, k, v: sum(1 for x in d.values() if x[k] == v)  # noqa: E731
    return {'trace_version': TRACE_VERSION,
            'scope': {'catalogs': catalogs or [e['id'] for e in idx['catalogs']], 'requirements_from': sources},
            'summary': {'test_cases': len(review), 'TRACEABLE': count(review, 'class', 'TRACEABLE'),
                        'UNTRACEABLE': count(review, 'class', 'UNTRACEABLE'),
                        'BROKEN REFERENCE': count(review, 'class', 'BROKEN REFERENCE'),
                        'READY': count(review, 'readiness', 'READY'), 'BLOCKED': count(review, 'readiness', 'BLOCKED'),
                        'requirements': len(cov), 'COVERED': count(cov, 'state', 'COVERED'),
                        'EXPLAINED': count(cov, 'state', 'EXPLAINED'), 'GAP': count(cov, 'state', 'GAP')},
            'coverage': cov, 'review': review}


def to_md(rep, title):
    s = rep['summary']
    out = [f'# Test-case review and coverage - {title}', '',
           f'Trace version {rep["trace_version"]}. Catalogs: {", ".join(rep["scope"]["catalogs"])}. '
           f'Requirements from: {", ".join(rep["scope"]["requirements_from"])}.', '',
           '## Summary', '', '| Item | Count |', '|---|---|']
    out += [f'| {k} | {v} |' for k, v in s.items()]
    out += ['', '## Coverage gaps and explanations', '', '| Requirement | State | Reason |', '|---|---|---|']
    rows = [(r, v) for r, v in rep['coverage'].items() if v['state'] != 'COVERED']
    out += [f'| {r} | {v["state"]}' + (f' ({v["decision"]})' if 'decision' in v else '') + f' | {v["reason"]} |' for r, v in rows] or ['| - | - | - |']
    out += ['', '## Test cases needing attention', '', '| Test case | Catalog | Class | Readiness | Reason |', '|---|---|---|---|---|']
    rows = [(t, v) for t, v in rep['review'].items() if v['class'] != 'TRACEABLE']
    out += [f'| {t} | {v["catalog"]} | {v["class"]} | {v["readiness"]} | {v["reason"]} |' for t, v in rows] or ['| - | - | - | - | - |']
    out += ['', '## Coverage by requirement', '', '| Requirement | Test cases |', '|---|---|']
    out += [f'| {r} | {", ".join(v.get("test_cases", [])) or "-"} |' for r, v in rep['coverage'].items()]
    return '\n'.join(out) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description='Traceability, coverage and test-case review')
    ap.add_argument('--catalog', action='append')
    ap.add_argument('--requirements-from', action='append')
    ap.add_argument('--index', help='default: <package>/index/sources.json')
    ap.add_argument('--out-dir')
    qa_profile.add_profile_args(ap)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        profile = qa_profile.profile_from_args(a)
        pkg = rc.package_dir(profile)
        rep = build(profile, a.root, a.index or os.path.join(pkg, 'index', 'sources.json'), a.catalog, a.requirements_from)
    except qa_profile.ProfileError as e:
        print('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in e.problems), file=sys.stderr)
        return 2
    except rc.InputError as e:
        print('ERROR: ' + '\n'.join(e.problems), file=sys.stderr)
        return 2
    out_dir = a.out_dir or os.path.join(pkg, 'review')
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, 'trace.json'), 'w', encoding='utf-8') as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)
        f.write('\n')
    with open(os.path.join(out_dir, 'coverage-report.md'), 'w', encoding='utf-8') as f:
        f.write(to_md(rep, profile['project']['display_name']))
    s = rep['summary']
    print(f'test cases {s["test_cases"]}: traceable {s["TRACEABLE"]}, untraceable {s["UNTRACEABLE"]}, '
          f'broken {s["BROKEN REFERENCE"]}; READY {s["READY"]}, BLOCKED {s["BLOCKED"]}')
    print(f'requirements {s["requirements"]}: covered {s["COVERED"]}, explained {s["EXPLAINED"]}, gap {s["GAP"]}')
    print(f'report: {os.path.join(out_dir, "coverage-report.md")}')
    return 1 if s['GAP'] or s['BROKEN REFERENCE'] or s['UNTRACEABLE'] else 0


if __name__ == '__main__':
    sys.exit(main())
