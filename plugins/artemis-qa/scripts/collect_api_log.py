#!/usr/bin/env python3
"""Collect redacted API evidence for one scenario from the verified test device (read-only adb).

Usage (from the project root; add --app <app> in a monorepo, or --profile PATH):
  python -I -B -X utf8 <skill>/scripts/collect_api_log.py start
      clear logcat on the verified device before a scenario (adb logcat -c)
  python -I -B -X utf8 <skill>/scripts/collect_api_log.py stop <TC-ID>
      read logcat once (adb logcat -d -v time), parse it with the profile's capture adapter into
      $QA_DIR/evidence/<TC-ID>/api.json + api.log, print the summary, then check the hosts against
      the run's environment (init_run.py check).

QA_DIR (environment variable or --qa-dir) is required:
  - <runs.dir>/_staging only for the first ENV-CHECK capture (then run init_run.py create);
  - otherwise the run folder <runs.dir>/run-YYYY-MM-DD-<env> printed by init_run.py.
Device: only the device recorded in $QA_DIR/device_state.json by device_gate.py full. --serial,
ANDROID_SERIAL or ARTEMIS_DEVICE_ID naming another device -> STOP. No device_state.json -> STOP.
Raw logcat is kept in memory only and is never written to disk. No other adb command is used.

Exit codes: 0 ok | 1 usage | 2 profile, QA_DIR, device, adapter or git-ignore problem |
            3 / 4 from the environment check (3 mismatch or unknown host, 4 production).
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_profile  # noqa: E402
import init_run  # noqa: E402
import capture  # noqa: E402

TC_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')


def adb(args):
    """Run one read-only adb command; return (returncode, stdout bytes, stderr text)."""
    try:
        r = subprocess.run(['adb', *args], capture_output=True)
    except FileNotFoundError:
        return 127, b'', 'adb not found on PATH'
    return r.returncode, r.stdout, r.stderr.decode('utf-8', 'replace')


def verified_serial(qa_dir, explicit=None):
    """The serial proven by the device gate. Any other named device is a STOP."""
    p = os.path.join(qa_dir, 'device_state.json')
    if not os.path.isfile(p):
        return None, f'ERROR: no {p}. Run device_gate.py full --qa-dir {qa_dir} first (no action on an unverified device).'
    with open(p, encoding='utf-8') as f:
        serial = json.load(f).get('serial')
    if not serial:
        return None, f'ERROR: {p} has no serial. Run the full device check again.'
    for name, value in (('--serial', explicit), ('ANDROID_SERIAL', os.environ.get('ANDROID_SERIAL')),
                        ('ARTEMIS_DEVICE_ID', os.environ.get('ARTEMIS_DEVICE_ID'))):
        if value and value != serial:
            return None, f'ERROR: {name}={value} differs from the verified device {serial}. STOP and tell the user.'
    return serial, None


def valid_qa_dir(qa_dir, profile):
    runs = init_run.runs_dir(profile)
    envs = '|'.join(re.escape(e) for e in profile['environments']['targets'])
    if qa_dir == f'{runs}/_staging':
        return True
    return re.fullmatch(rf'{re.escape(runs)}/run-\d{{4}}-\d{{2}}-\d{{2}}-({envs})', qa_dir) is not None


def main(argv=None):
    ap = argparse.ArgumentParser(description='Collect redacted API evidence (read-only adb)')
    ap.add_argument('cmd', choices=['start', 'stop'])
    ap.add_argument('tc', nargs='?')
    ap.add_argument('--serial')
    ap.add_argument('--qa-dir')
    qa_profile.add_profile_args(ap)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        profile = qa_profile.profile_from_args(a)
    except qa_profile.ProfileError as e:
        print('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in e.problems), file=sys.stderr)
        return 2
    adapter = capture.load(profile['capture']['adapter'])
    if adapter is None:
        print(f'ERROR: capture adapter "{profile["capture"]["adapter"]}": no API evidence and no environment detection are possible. '
              f'STOP and tell the user.', file=sys.stderr)
        return 2
    if a.cmd == 'stop' and (not a.tc or not TC_RE.match(a.tc)):
        print('ERROR: stop needs a scenario id (letters, digits, . _ -), e.g. TC-01', file=sys.stderr)
        return 1

    runs = init_run.runs_dir(profile)
    qa_dir = (a.qa_dir or os.environ.get('QA_DIR') or '').replace('\\', '/').rstrip('/')
    if not qa_dir:
        print(f'ERROR: QA_DIR is not set. First capture ENV-CHECK with QA_DIR={runs}/_staging, then run '
              f'init_run.py create and use the QA_DIR it prints.', file=sys.stderr)
        return 2
    if not valid_qa_dir(qa_dir, profile):
        print(f'ERROR: QA_DIR "{qa_dir}" does not follow {runs}/run-YYYY-MM-DD-<env> (or {runs}/_staging).', file=sys.stderr)
        return 2
    try:
        init_run.ensure_ignored(a.root, runs)
    except SystemExit as e:
        return int(e.code or 2)
    serial, err = verified_serial(qa_dir, a.serial)
    if err:
        print(err, file=sys.stderr)
        return 2

    if a.cmd == 'start':
        code, _, err = adb(['-s', serial, 'logcat', '-c'])
        if code != 0:
            print(f'ERROR: adb logcat -c failed on {serial}: {err.strip()}', file=sys.stderr)
            return 2
        print(f'logcat cleared on {serial}')
        return 0

    code, raw, err = adb(['-s', serial, 'logcat', '-d', '-v', 'time'])
    if code != 0:
        print(f'ERROR: adb logcat -d failed on {serial}: {err.strip()}', file=sys.stderr)
        return 2
    lines = raw.decode('utf-8', 'replace').splitlines(keepends=True)
    del raw
    out = f'{qa_dir}/evidence/{a.tc}'
    _, _, text = adapter.run(lines, out, profile)
    print('\n'.join(text))
    if qa_dir == f'{runs}/_staging':
        return 0
    try:
        return init_run.check(argparse.Namespace(qa_dir=qa_dir, evidence_dir=out), profile)
    except SystemExit as e:
        return int(e.code or 0)


if __name__ == '__main__':
    sys.exit(main())
