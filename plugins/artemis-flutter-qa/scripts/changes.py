#!/usr/bin/env python3
"""Change detection for the requirements analysis (stage 10, T2 / N5): re-analyze only what changed.

Usage (from the project root; add --app <app> in a monorepo):
  snapshot: python -I -B -X utf8 <skill>/scripts/changes.py snapshot   -> <package>/index/manifest.json
  diff:     python -I -B -X utf8 <skill>/scripts/changes.py diff [--out FILE]

The manifest records what the last analysis was based on: the index (file, section and statement hashes
of every source and catalog), the analyzer and index versions, the rules-version of every Core reference
and the hash of every Core template. `snapshot` is taken right after an analysis is finished.
`diff` compares the current, re-built index with it and prints:
  - FULL re-analysis when the analyzer, index, rules or template versions changed, or there is no manifest;
  - otherwise the requirement IDs added / changed / removed, the test cases whose own text changed, and the
    test cases affected through the IDs they cite (or the decisions that cite those IDs). Everything else
    keeps its previous analysis.
The index must be current (every source hash is re-checked). Deterministic, no timestamps.
Exit codes: 0 nothing changed | 1 changes found (see the list) | 2 input problem.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import qa_profile  # noqa: E402
import index_sources  # noqa: E402
import readiness_check as rc  # noqa: E402

MANIFEST_VERSION = '1'


def core_versions():
    rules = {}
    for p in sorted(glob.glob(os.path.join(SKILL, 'references', '*.md'))):
        with open(p, encoding='utf-8') as f:
            m = re.search(r'^rules-version:\s*(\S+)', f.read(), re.M)
        rules[os.path.basename(p)] = m.group(1) if m else None
    templates = {}
    for p in sorted(glob.glob(os.path.join(SKILL, 'templates', '*'))):
        with open(p, 'rb') as f:
            templates[os.path.basename(p)] = hashlib.sha256(f.read()).hexdigest()[:12]
    return {'analyzer_version': qa_profile.ANALYZER_VERSION, 'index_version': index_sources.INDEX_VERSION,
            'rules': rules, 'templates': templates}


def flatten(idx):
    """{'req': {ID: hash}, 'tc': {ID: {'hash', 'refs'}}, 'files': {path: sha}, 'sections': {path#title@start: sha}}"""
    out = {'req': {}, 'req_refs': {}, 'tc': {}, 'files': {}, 'sections': {}}
    for kind in ('docs', 'catalogs'):
        for e in idx[kind]:
            for f in e['files']:
                out['files'][f['path']] = f['sha256']
                for s in f['sections']:
                    out['sections'][f'{f["path"]}#{s["title"]}'] = s['sha256']
                for ident, v in f['ids'].items():
                    if v['defined_at'] is None:
                        continue
                    if kind == 'docs':
                        out['req'][ident] = v['statement_sha256']
                        out['req_refs'][ident] = v['refs']
                    else:
                        out['tc'][ident] = {'hash': v['statement_sha256'], 'refs': v['refs']}
    return out


def snapshot(idx):
    return {'manifest_version': MANIFEST_VERSION, 'versions': core_versions(), 'state': flatten(idx)}


def diff(manifest, idx):
    cur = {'versions': core_versions(), 'state': flatten(idx)}
    if manifest is None:
        return {'full': ['no manifest: first analysis'], 'changed': {}, 'affected_test_cases': {}}
    full = []
    old_v, new_v = manifest['versions'], cur['versions']
    for key in ('analyzer_version', 'index_version'):
        if old_v[key] != new_v[key]:
            full.append(f'{key} {old_v[key]} -> {new_v[key]}')
    for group in ('rules', 'templates'):
        for name in sorted(set(old_v[group]) | set(new_v[group])):
            if old_v[group].get(name) != new_v[group].get(name):
                full.append(f'{group} {name}: {old_v[group].get(name)} -> {new_v[group].get(name)}')
    o, n = manifest['state'], cur['state']
    req = {'added': sorted(set(n['req']) - set(o['req'])), 'removed': sorted(set(o['req']) - set(n['req'])),
           'changed': sorted(i for i in set(o['req']) & set(n['req']) if o['req'][i] != n['req'][i])}
    tc = {'added': sorted(set(n['tc']) - set(o['tc'])), 'removed': sorted(set(o['tc']) - set(n['tc'])),
          'changed': sorted(i for i in set(o['tc']) & set(n['tc']) if o['tc'][i]['hash'] != n['tc'][i]['hash'])}
    touched = set(req['added']) | set(req['removed']) | set(req['changed'])
    # a decision that cites a touched requirement, or a touched decision, affects the test cases citing either
    for d, refs in list(n['req_refs'].items()) + list(o['req_refs'].items()):
        if d in touched:
            touched |= set(refs)
    for d, refs in n['req_refs'].items():
        if touched & set(refs):
            touched.add(d)
    affected = {}
    for t, v in n['tc'].items():
        if t in tc['added'] or t in tc['changed']:
            affected[t] = ['own text ' + ('added' if t in tc['added'] else 'changed')]
            continue
        hit = sorted(touched & set(v['refs']))
        if hit:
            affected[t] = [f'cites {", ".join(hit)}']
    files = sorted(p for p in set(o['files']) | set(n['files']) if o['files'].get(p) != n['files'].get(p))
    sections = sorted(s for s in set(o['sections']) | set(n['sections']) if o['sections'].get(s) != n['sections'].get(s))
    return {'full': full, 'changed': {'files': files, 'sections': sections, 'requirements': req, 'test_cases': tc},
            'affected_test_cases': dict(sorted(affected.items()))}


def has_changes(d):
    c = d['changed']
    return bool(d['full'] or c.get('files') or c.get('sections') or d['affected_test_cases']
                or any(c.get(k, {}).get(x) for k in ('requirements', 'test_cases') for x in ('added', 'removed', 'changed')))


def main(argv=None):
    ap = argparse.ArgumentParser(description='Requirements change detection')
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('snapshot')
    d = sub.add_parser('diff')
    d.add_argument('--out')
    for p in (s, d):
        p.add_argument('--index', help='default: <package>/index/sources.json')
        p.add_argument('--manifest', help='default: <package>/index/manifest.json')
        qa_profile.add_profile_args(p)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        profile = qa_profile.profile_from_args(a)
        pkg = rc.package_dir(profile)
        idx = rc.load_index(a.index or os.path.join(pkg, 'index', 'sources.json'), profile, a.root)
    except qa_profile.ProfileError as e:
        print('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in e.problems), file=sys.stderr)
        return 2
    except rc.InputError as e:
        print('ERROR: ' + '\n'.join(e.problems), file=sys.stderr)
        return 2
    mpath = a.manifest or os.path.join(pkg, 'index', 'manifest.json')
    if a.cmd == 'snapshot':
        os.makedirs(os.path.dirname(os.path.abspath(mpath)), exist_ok=True)
        with open(mpath, 'w', encoding='utf-8') as f:
            json.dump(snapshot(idx), f, indent=1, ensure_ascii=False, sort_keys=True)
            f.write('\n')
        st = flatten(idx)
        print(f'manifest: {mpath} ({len(st["req"])} requirements, {len(st["tc"])} test cases, {len(st["files"])} files)')
        return 0
    manifest = None
    if os.path.isfile(mpath):
        with open(mpath, encoding='utf-8') as f:
            manifest = json.load(f)
        if manifest.get('manifest_version') != MANIFEST_VERSION:
            manifest = None
    res = diff(manifest, idx)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(res, f, indent=1, ensure_ascii=False)
            f.write('\n')
    if res['full']:
        print('FULL re-analysis: ' + '; '.join(res['full']))
    else:
        c = res['changed']
        for k in ('requirements', 'test_cases'):
            for x in ('added', 'changed', 'removed'):
                if c[k][x]:
                    print(f'{k} {x}: {", ".join(c[k][x])}')
        for t, why in res['affected_test_cases'].items():
            print(f're-analyze {t}: {"; ".join(why)}')
        if not has_changes(res):
            print('no changes since the last analysis')
    return 1 if has_changes(res) else 0


if __name__ == '__main__':
    sys.exit(main())
