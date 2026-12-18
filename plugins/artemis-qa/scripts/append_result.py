#!/usr/bin/env python3
"""Persist one result as soon as it is decided (stage 18, T10): validate the entry, then write results.json atomically.

Usage:
  python -I -B -X utf8 <skill>/scripts/append_result.py <QA_DIR> <kind> --json ENTRY.json [--replace --reason "why"]
  python -I -B -X utf8 <skill>/scripts/append_result.py <QA_DIR> check

kind: scenario | defect | preflight | side_effect | observation | ambiguity | proposed
  scenario/defect/observation are keyed by `id`, preflight by `id`; side_effect, ambiguity and proposed are appended.
The entry is validated against schemas/results.schema.json ($defs) and, for a FAIL scenario, against the FAIL
record fields (render_report.missing_fail_fields). An existing id is refused unless --replace with --reason; a
replacement logs every changed field in revision_log.changes (old, new, reason, date, source) and keeps the
first status as original_status. The caller never needs to read or rewrite the whole results file.
`check` validates every entry already in the file (read-only).
The results file must be inside a run folder created by init_run.py (run_env.json next to it).
Exit codes: 0 written / valid | 1 entry invalid (nothing written) | 2 usage or file problem.
"""
import argparse
import copy
import datetime
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_profile  # noqa: E402
import render_report  # noqa: E402

SCHEMA = os.path.join(HERE, '..', 'schemas', 'results.schema.json')
KINDS = {'scenario': ('scenarios', 'id'), 'defect': ('defects', 'id'), 'observation': ('observations', 'id'),
         'preflight': ('run.preflight', 'id'), 'side_effect': ('run.side_effects', None),
         'ambiguity': ('ambiguities', None), 'proposed': ('proposed', None)}


def resolved_schema():
    with open(SCHEMA, encoding='utf-8') as f:
        schema = json.load(f)
    defs = schema['$defs']

    def inline(node):
        if isinstance(node, dict):
            if '$ref' in node:
                return inline(copy.deepcopy(defs[node['$ref'].rsplit('/', 1)[1]]))
            return {k: inline(v) for k, v in node.items()}
        if isinstance(node, list):
            return [inline(x) for x in node]
        return node
    return inline(defs)


def entry_problems(kind, entry, defs, framework=None):
    """framework: the run's app framework (run_env.json); an app-side owner must name it (Flutter or React Native)."""
    problems = []
    qa_profile._validate(entry, defs[kind], kind, problems)
    if framework in qa_profile.FRAMEWORKS and kind in ('scenario', 'defect'):
        mine = qa_profile.FRAMEWORKS[framework][0]
        others = {n for n, _ in qa_profile.FRAMEWORKS.values()} - {mine}
        if entry.get('owner') in others:
            problems.append(f'owner {entry["owner"]!r}: this run tests a {mine} app; use {mine!r}')
    if kind == 'scenario' and entry.get('status') == 'FAIL':
        gaps = render_report.missing_fail_fields(entry)
        if gaps:
            problems.append('FAIL record missing: ' + ', '.join(gaps))
    if kind == 'scenario' and entry.get('status') in ('PASS', 'FAIL') and entry.get('device_executed') is False:
        problems.append(f'{entry["status"]} without device execution (API or code checks alone are not a device result)')
    if kind == 'scenario' and entry.get('status') == 'NOT RUN' and entry.get('device_executed'):
        problems.append('NOT RUN but device_executed is true')
    return problems


def container(data, path):
    cur = data
    parts = path.split('.')
    for p in parts[:-1]:
        cur = cur.setdefault(p, {})
    return cur.setdefault(parts[-1], [])


def write_atomic(path, data):
    fd, tmp = tempfile.mkstemp(prefix='.results-', suffix='.tmp', dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write('\n')
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Append one validated result to results.json')
    ap.add_argument('qa_dir')
    ap.add_argument('kind', choices=sorted(KINDS) + ['check'])
    ap.add_argument('--json', help='entry file (JSON object), or - for stdin')
    ap.add_argument('--replace', action='store_true')
    ap.add_argument('--reason')
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if not os.path.isfile(os.path.join(a.qa_dir, 'run_env.json')):
        print(f'ERROR: {a.qa_dir} is not a run folder created by init_run.py (no run_env.json)', file=sys.stderr)
        return 2
    path = os.path.join(a.qa_dir, 'results.json')
    data = {'run': {'schema_version': 2}, 'scenarios': []}
    if os.path.isfile(path):
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    defs = resolved_schema()
    with open(os.path.join(a.qa_dir, 'run_env.json'), encoding='utf-8') as f:
        framework = json.load(f).get('framework', 'flutter')   # runs made before 1.1.0 are Flutter runs
    if a.kind == 'check':
        problems = []
        for kind, (where, _key) in KINDS.items():
            for i, e in enumerate(container(copy.deepcopy(data), where)):
                ident = e.get('id', '') if isinstance(e, dict) else ''
                problems += [f'{where}[{i}] {ident}: {p}' for p in entry_problems(kind, e, defs, framework)]
        print('\n'.join(problems) or f'{path}: every entry is valid')
        return 1 if problems else 0
    if not a.json:
        print('ERROR: --json ENTRY is required', file=sys.stderr)
        return 2
    try:
        if a.json == '-':
            entry = json.load(sys.stdin)
        else:
            with open(a.json, encoding='utf-8') as f:
                entry = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f'ERROR: cannot read the entry: {e}', file=sys.stderr)
        return 2
    if not isinstance(entry, dict):
        print('ERROR: the entry must be a JSON object', file=sys.stderr)
        return 2
    problems = entry_problems(a.kind, entry, defs, framework)
    if problems:
        print('INVALID (nothing written):\n' + '\n'.join(f'  - {p}' for p in problems))
        return 1
    where, key = KINDS[a.kind]
    items = container(data, where)
    if key:
        idx = next((i for i, x in enumerate(items) if x.get(key) == entry[key]), None)
        if idx is not None:
            if not (a.replace and a.reason and a.reason.strip()):
                print(f'INVALID (nothing written): {a.kind} {entry[key]} already exists; use --replace --reason "why"')
                return 1
            old = items[idx]
            today = datetime.date.today().isoformat()
            log = data.setdefault('revision_log', {}).setdefault('changes', [])
            for field in sorted(set(old) | set(entry)):
                if old.get(field) != entry.get(field) and field != 'original_status':
                    log.append({'scenario': entry[key], 'field': field, 'old': old.get(field), 'new': entry.get(field),
                                'reason': a.reason.strip(), 'date': today, 'source': 'append_result'})
            if a.kind == 'scenario' and old.get('status') != entry.get('status'):
                entry['original_status'] = old.get('original_status') or old.get('status')
            items[idx] = entry
        else:
            items.append(entry)
    else:
        items.append(entry)
    write_atomic(path, data)
    n = len(data.get('scenarios', []))
    print(f'saved {a.kind} {entry.get(key) if key else ""} -> {path} ({n} scenario(s) in the file)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
