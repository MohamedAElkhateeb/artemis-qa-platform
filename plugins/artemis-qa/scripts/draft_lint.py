#!/usr/bin/env python3
"""Lint documentation drafts (stage 8-9, Gate 2): every statement classified and sourced; no false approval.

Usage (from the project root; add --app <app> in a monorepo):
  python -I -B -X utf8 <skill>/scripts/draft_lint.py [DRAFT.md ...]      (default: every <package>/drafts/*.md)

A draft (templates/draft.md) has `feature:`, `kind:` and `status:` lines and one table:
  | Statement ID | Statement | Class | Sources | Note |
Classes and the sources each one needs (Sources cell: `;`-separated, prefixed):
  CONFIRMED               req:<ID> of an approved, READY requirement (readiness gate)
  OBSERVED (code)         code:<path>:<line> that exists
  OBSERVED (API)          api:<METHOD> <path>  or  api:<evidence reference>
  OBSERVED (device)       device:<evidence reference>
  INFERRED                at least one source AND q:<Q-ID> (an inference is asked, never approved as is)
  UNKNOWN                 q:<Q-ID>
  CONFLICT                cf:<CF-ID> listed in conflicts.md
  NEEDS PRODUCT DECISION  q:<Q-ID>
Every q: must exist in <package>/open-questions.md. `status: approved` is never valid in a draft.
approvals.md rows for a draft statement are accepted only for CONFIRMED and OBSERVED statements; one ID per
row (a general approval, a range or a list is rejected by the readiness gate's parser).
Exit codes: 0 clean | 1 lint problems | 2 input problem.
"""
import argparse
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_profile  # noqa: E402
import readiness_check as rc  # noqa: E402

CLASSES = ('CONFIRMED', 'OBSERVED (code)', 'OBSERVED (API)', 'OBSERVED (device)', 'INFERRED', 'UNKNOWN', 'CONFLICT',
           'NEEDS PRODUCT DECISION')
APPROVABLE = ('CONFIRMED', 'OBSERVED (code)', 'OBSERVED (API)', 'OBSERVED (device)')
STATUSES = ('draft', 'in review')
KINDS = ('business_logic', 'user_flow', 'decisions', 'api', 'other')
SID = re.compile(r'^[A-Z][A-Z0-9]*(-[A-Z0-9]+)*-\d{2,3}$')
PREFIXES = ('req', 'code', 'api', 'device', 'doc', 'cf', 'q')
LINT_VERSION = '1'


def parse_sources(cell):
    out, bad = [], []
    for part in (p.strip() for p in cell.split(';')):
        if not part or part == '-':
            continue
        key, sep, val = part.partition(':')
        if sep and key.strip().lower() in PREFIXES and val.strip():
            out.append((key.strip().lower(), val.strip()))
        else:
            bad.append(part)
    return out, bad


def front(lines, key):
    for line in lines:
        m = re.match(rf'^{key}:\s*(.*?)\s*$', line.strip(), re.I)
        if m:
            return m.group(1)
    return None


class Linter:
    def __init__(self, profile, root, index_path):
        self.root, self.pkg = root, rc.package_dir(profile)
        self.questions = {r.get('q-id') for _, r in rc.parse_table(os.path.join(self.pkg, 'open-questions.md'), 'Q-ID')}
        self.cfs = {r.get('cf-id') for _, r in rc.parse_table(os.path.join(self.pkg, 'conflicts.md'), 'CF-ID')}
        self.gate, self.gate_problem = None, None
        try:
            idx = rc.load_index(index_path, profile, root)
            defs = rc.definitions(idx)
            self.gate = rc.Gate(root, idx, rc.load_approvals(self.pkg, defs), rc.load_conflicts(self.pkg, defs),
                                rc.load_settings(self.pkg))
        except rc.InputError as e:
            self.gate_problem = '; '.join(e.problems)
        self.approval_ids = {r.get('statement id') for _, r in rc.parse_table(os.path.join(self.pkg, 'approvals.md'), 'Statement ID')}

    def code_ok(self, ref):
        m = re.match(r'^(.+?):(\d+)$', ref)
        if not m:
            return False
        path = os.path.join(self.root, m.group(1))
        if not os.path.isfile(path):
            return False
        with open(path, encoding='utf-8', errors='replace') as f:
            return 1 <= int(m.group(2)) <= sum(1 for _ in f)

    def lint(self, path):
        problems, stats = [], {c: 0 for c in CLASSES}
        rel = os.path.relpath(path, self.root).replace('\\', '/')
        with open(path, encoding='utf-8-sig') as f:
            lines = f.read().splitlines()
        if self.gate_problem:
            problems.append(f'{rel}: readiness inputs are invalid ({self.gate_problem})')
        status = (front(lines, 'status') or '').lower()
        if status not in STATUSES:
            problems.append(f'{rel}: status must be one of {STATUSES} (a draft is never approved; approvals live in approvals.md)')
        if (front(lines, 'kind') or '') not in KINDS:
            problems.append(f'{rel}: kind must be one of {KINDS}')
        if not front(lines, 'feature'):
            problems.append(f'{rel}: feature is missing (drafts are written feature by feature)')
        rows = rc.parse_table(path, 'Statement ID')
        if not rows:
            problems.append(f'{rel}: no statement table (| Statement ID | Statement | Class | Sources | Note |)')
        seen = set()
        for n, row in rows:
            where = f'{rel}:{n}'
            sid, cls = row.get('statement id', ''), row.get('class', '')
            if not SID.match(sid):
                problems.append(f'{where}: statement ID {sid!r} must look like XX-UF-01')
            if sid in seen:
                problems.append(f'{where}: duplicate statement ID {sid}')
            seen.add(sid)
            if not row.get('statement'):
                problems.append(f'{where}: {sid} has no statement text')
            if cls not in CLASSES:
                problems.append(f'{where}: {sid} class {cls!r} is not one of {CLASSES}')
                continue
            stats[cls] += 1
            srcs, bad = parse_sources(row.get('sources', ''))
            if bad:
                problems.append(f'{where}: {sid} source(s) {bad} need a prefix ({", ".join(p + ":" for p in PREFIXES)})')
            kinds = {k for k, _ in srcs}
            need = {'CONFIRMED': 'req', 'OBSERVED (code)': 'code', 'OBSERVED (API)': 'api', 'OBSERVED (device)': 'device',
                    'UNKNOWN': 'q', 'CONFLICT': 'cf', 'NEEDS PRODUCT DECISION': 'q', 'INFERRED': 'q'}[cls]
            if need not in kinds:
                problems.append(f'{where}: {sid} is {cls} but cites no {need}: source')
            if cls == 'INFERRED' and not kinds - {'q'}:
                problems.append(f'{where}: {sid} is INFERRED but names nothing it was inferred from')
            for k, v in srcs:
                if k == 'q' and v not in self.questions:
                    problems.append(f'{where}: {sid} cites {v}, which is not in open-questions.md')
                if k == 'cf' and v not in self.cfs:
                    problems.append(f'{where}: {sid} cites {v}, which is not in conflicts.md')
                if k == 'code' and not self.code_ok(v):
                    problems.append(f'{where}: {sid} code reference {v!r} is not an existing path:line')
                if k == 'req' and cls == 'CONFIRMED':
                    if self.gate is None:
                        problems.append(f'{where}: {sid} CONFIRMED cannot be checked: {self.gate_problem}')
                    else:
                        state, why = self.gate.requirement(v)
                        if state != rc.READY:
                            problems.append(f'{where}: {sid} is CONFIRMED but {v} is {state} ({why}); use another class')
            if sid in self.approval_ids and cls not in APPROVABLE:
                problems.append(f'{where}: {sid} is {cls} but approvals.md has a row for it; resolve the question first')
        return problems, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description='Lint documentation drafts')
    ap.add_argument('drafts', nargs='*')
    ap.add_argument('--index', help='default: <package>/index/sources.json')
    qa_profile.add_profile_args(ap)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        profile = qa_profile.profile_from_args(a)
        pkg = rc.package_dir(profile)
        drafts = a.drafts or sorted(glob.glob(os.path.join(pkg, 'drafts', '*.md')))
        if not drafts:
            raise rc.InputError([f'no drafts given and none under {os.path.join(pkg, "drafts")}'])
        linter = Linter(profile, a.root, a.index or os.path.join(pkg, 'index', 'sources.json'))
    except qa_profile.ProfileError as e:
        print('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in e.problems), file=sys.stderr)
        return 2
    except rc.InputError as e:
        print('ERROR: ' + '\n'.join(e.problems), file=sys.stderr)
        return 2
    total = []
    for d in drafts:
        if not os.path.isfile(d):
            print(f'ERROR: draft not found: {d}', file=sys.stderr)
            return 2
        problems, stats = linter.lint(d)
        total += problems
        print(f'{d}: ' + ', '.join(f'{k} {v}' for k, v in stats.items() if v) + (f'; {len(problems)} problem(s)' if problems else '; clean'))
    for p in total:
        print(f'  - {p}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
