#!/usr/bin/env python3
"""Create the run folder <runs.dir>/run-YYYY-MM-DD-<env> from the host the app ACTUALLY called.

The environment is never taken from the date, the project name or a guess. It is read from the
ENV-CHECK capture (capture adapter -> api.json `host`) and classified with the project profile
(rule R in qa_profile.py: production, ignored, exact environment host, otherwise unknown).

Usage (from the project root; add --app <app> in a monorepo, or --profile PATH):
  python -I -B -X utf8 <skill>/scripts/init_run.py create [--staging <runs.dir>/_staging] [--date YYYY-MM-DD]
                                                          [--resume] [--env-approved ENV]
      Reads <staging>/evidence/ENV-CHECK/api.json, detects the environment, creates
      <runs.dir>/run-<date>-<env>/, moves the ENV-CHECK evidence (and the device gate's
      device_state.json) into it, writes run_env.json and
      prints the QA_DIR to export. --date defaults to today's local date (the run date only).
      An existing folder is refused unless --resume is given (continue the same run).
      An environment with requires_approval = true needs --env-approved <env>, given only after the
      user approved testing on it for this run.
  python -I -B -X utf8 <skill>/scripts/init_run.py check <QA_DIR> <evidence_dir>
      After each capture: every backend API host in <evidence_dir>/api.json must belong to the
      environment recorded in <QA_DIR>/run_env.json.

Before anything is created or moved, `git check-ignore` must confirm that runs.dir is ignored.

Exit codes: 0 ok | 2 usage, profile problem, missing capture, runs.dir not git-ignored |
            3 environment unknown, mixed, mismatched or not approved | 4 production host (stop testing).
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qa_profile  # noqa: E402


def fail(code, msg):
    print(msg, file=sys.stderr)
    sys.exit(code)


def runs_dir(profile):
    return profile['runs']['dir'].replace('\\', '/').rstrip('/')


def ensure_ignored(root, runs):
    """Fail-closed: the run folder root must be git-ignored before anything is written into it."""
    try:
        r = subprocess.run(['git', 'check-ignore', '-q', runs + '/'], cwd=root, capture_output=True,
                           env=dict(os.environ, GIT_OPTIONAL_LOCKS='0'))
    except FileNotFoundError:
        fail(2, 'ERROR: git is not available, so it cannot be confirmed that runs.dir is git-ignored. STOP.')
    if r.returncode != 0:
        fail(2, f'ERROR: {runs}/ is not confirmed git-ignored (git check-ignore exit {r.returncode}). '
                f'Run data must never be committable. Ask the user; do not edit .gitignore without approval.')


def load_calls(evidence_dir):
    p = os.path.join(evidence_dir, 'api.json')
    if not os.path.isfile(p):
        fail(2, f'ERROR: no capture at {p}. Run collect_api_log.py stop first.')
    with open(p, encoding='utf-8') as f:
        d = json.load(f)
    return d.get('calls', []) if isinstance(d, dict) else d


def tenant_of(headers, name):
    if not name or not headers:
        return None
    if name in headers:
        return headers[name]
    low = name.lower()
    return next((v for k, v in headers.items() if k.lower() == low), None)


def classify(calls, profile):
    """Return (envs, api_hosts, tenants, production_hosts, unknown_hosts)."""
    envs, hosts, tenants, prod, unknown = set(), set(), set(), set(), set()
    tenant_header = profile['capture'].get('tenant_header')
    for c in calls:
        host = (c.get('host') or '').strip().lower()
        if not host:
            continue
        kind, env = qa_profile.classify_host(profile, host)
        if kind == 'PRODUCTION':
            prod.add(host)
        elif kind == 'UNKNOWN':
            unknown.add(host)
        elif kind == 'ENV':
            envs.add(env)
            hosts.add(host)
            t = tenant_of(c.get('headers') or {}, tenant_header)
            if t:
                tenants.add(str(t))
    return envs, hosts, tenants, prod, unknown


def create(a, profile):
    runs = runs_dir(profile)
    staging = (a.staging or f'{runs}/_staging').replace('\\', '/').rstrip('/')
    ev = os.path.join(staging, 'evidence', 'ENV-CHECK')
    envs, hosts, tenants, prod, unknown = classify(load_calls(ev), profile)
    if prod:
        fail(4, f'STOP: production host {sorted(prod)} in ENV-CHECK. Do not test.')
    if unknown:
        fail(3, f'ERROR: unknown backend host(s) {sorted(unknown)}. Add them to the profile only after '
                f'confirming with the user; do not guess.')
    if len(envs) != 1:
        fail(3, f'ERROR: ENV-CHECK must hit exactly one backend environment, got {sorted(envs) or "none"} '
                f'(hosts {sorted(hosts)}). Re-open the app and capture again.')
    env = envs.pop()
    target = profile['environments']['targets'][env]
    if target.get('requires_approval') and a.env_approved != env:
        fail(3, f'STOP: environment "{env}" requires the user\'s explicit approval for this run. Ask the user; '
                f'after approval re-run with --env-approved {env}.')
    date = a.date or datetime.date.today().isoformat()
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
        fail(2, 'ERROR: --date must be YYYY-MM-DD')
    ensure_ignored(a.root, runs)
    run = f'{runs}/run-{date}-{env}'
    target_ev = os.path.join(run, 'evidence', 'ENV-CHECK')
    if os.path.exists(run) and not a.resume:
        fail(3, f'ERROR: {run} already exists. Use --resume to continue that run, or ask the user '
                f'how to name a second run of the same day and environment.')
    if os.path.exists(target_ev):
        fail(3, f'ERROR: {target_ev} already exists; not overwriting evidence.')
    os.makedirs(os.path.dirname(target_ev), exist_ok=True)
    shutil.move(ev, target_ev)
    dev_state = os.path.join(staging, 'device_state.json')   # device gate result travels with the run
    if os.path.isfile(dev_state) and not os.path.exists(os.path.join(run, 'device_state.json')):
        shutil.move(dev_state, os.path.join(run, 'device_state.json'))
    for d in (os.path.join(staging, 'evidence'), staging):
        try:
            os.rmdir(d)  # only removes empty folders
        except OSError:
            pass
    info = {'environment': env, 'api_hosts': sorted(hosts), 'tenant_ids': sorted(tenants),
            'detected_from': f'{run}/evidence/ENV-CHECK/api.json',
            'detected_at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
            'profile': profile['_path'], 'host_rule': 'R', 'analyzer_version': qa_profile.ANALYZER_VERSION,
            'framework': qa_profile.framework(profile)}
    if target.get('requires_approval'):
        info['environment_approved_for_run'] = True
    if not os.path.exists(os.path.join(run, 'run_env.json')):
        with open(os.path.join(run, 'run_env.json'), 'w', encoding='utf-8') as f:
            json.dump(info, f, indent=2)
    print(f'Environment: {env} | API host(s): {", ".join(sorted(hosts))} | tenant: {", ".join(sorted(tenants)) or "-"}')
    print(f'Run folder: {run}')
    print(f'export QA_DIR={run}')
    return 0


def check(a, profile):
    qa_dir = a.qa_dir.replace('\\', '/').rstrip('/')
    meta = os.path.join(qa_dir, 'run_env.json')
    if not os.path.isfile(meta):
        fail(2, f'ERROR: {meta} missing. Create the run with init_run.py create.')
    with open(meta, encoding='utf-8') as f:
        expected = json.load(f)['environment']
    envs, hosts, _, prod, unknown = classify(load_calls(a.evidence_dir), profile)
    if prod:
        fail(4, f'STOP: production host {sorted(prod)} captured. Do not continue testing.')
    bad = sorted(envs - {expected})
    if bad or unknown:
        fail(3, f'ERROR: run {qa_dir} is "{expected}" but this capture hit {bad + sorted(unknown)} '
                f'({sorted(hosts)}). The environment changed: stop and tell the user.')
    print(f'Environment check: OK ({expected})')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='Create or check a QA run folder')
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('create')
    c.add_argument('--staging')
    c.add_argument('--date')
    c.add_argument('--resume', action='store_true')
    c.add_argument('--env-approved', help='environment the user approved for this run')
    qa_profile.add_profile_args(c)
    k = sub.add_parser('check')
    k.add_argument('qa_dir')
    k.add_argument('evidence_dir')
    qa_profile.add_profile_args(k)
    a = ap.parse_args(argv)
    try:
        profile = qa_profile.profile_from_args(a)
    except qa_profile.ProfileError as e:
        fail(2, 'ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in e.problems))
    return create(a, profile) if a.cmd == 'create' else check(a, profile)


if __name__ == '__main__':
    sys.exit(main())
