#!/usr/bin/env python3
"""Device gate: prove which device the QA run acts on (read-only adb). Protocol: references/02-artemis-tools.md.

Usage (from the project root; add --app <app> in a monorepo, or --profile PATH):
  python -I -B -X utf8 <skill>/scripts/device_gate.py list
      every line of `adb devices -l`, in every state, as parsed
  python -I -B -X utf8 <skill>/scripts/device_gate.py full --method c [--serial S] --qa-dir DIR
      method (c): exactly ONE line in the whole `adb devices -l` output, in state `device`.
      Any other line, in any state, is ambiguous -> STOP.
  python -I -B -X utf8 <skill>/scripts/device_gate.py full --method a --serial S --artemis-confirmed --qa-dir DIR
      method (a): artemis-adb `list_devices` / `select_device` confirmed S as the target in state `device`
      (Claude saw it; this script cannot call MCP tools). S must also be in state `device` in adb.
  python -I -B -X utf8 <skill>/scripts/device_gate.py quick --qa-dir DIR
      one-line check: the fingerprint of `adb devices -l` is unchanged and the verified device is still in
      state `device`. Any difference -> exit 3: run the full check again.

`full` writes DIR/device_state.json: serial, model, method, fingerprint, time, ARTEMIS commit and
working-tree state and adbutils version (from --artemis-dir or ARTEMIS_HOME, read-only; else UNKNOWN).
DIR must be <runs.dir>/_staging or a run folder, and runs.dir must be git-ignored.
ANDROID_SERIAL, when set, must equal the verified device. A project-root .env that names
ARTEMIS_DEVICE_ID or ADB_DEVICE_SERIAL is reported (key names only, values are never read out).

Exit codes: 0 OK | 2 usage, profile, adb or folder problem | 3 STOP (not proven, ambiguous or changed).
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_profile  # noqa: E402
import init_run  # noqa: E402

KEY_RE = re.compile(r'\b(usb|product|model|device|transport_id):(\S+)')
PIN_KEYS = ('ARTEMIS_DEVICE_ID', 'ADB_DEVICE_SERIAL')


def adb(args):
    """Run one read-only adb command; return (returncode, stdout text, stderr text)."""
    try:
        r = subprocess.run(['adb', *args], capture_output=True)
    except FileNotFoundError:
        return 127, '', 'adb not found on PATH'
    return r.returncode, r.stdout.decode('utf-8', 'replace'), r.stderr.decode('utf-8', 'replace')


def parse_devices(text):
    """Every device line of `adb devices -l`, in every state. Header and daemon messages are skipped."""
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith('List of devices') or s.startswith('*'):
            continue
        parts = s.split(None, 1)
        serial, rest = parts[0], (parts[1] if len(parts) > 1 else '')
        m = KEY_RE.search(rest)
        state = (rest[:m.start()] if m else rest).strip() or 'unknown'
        fields = dict(KEY_RE.findall(rest))
        out.append({'serial': serial, 'state': state, 'model': fields.get('model'), 'product': fields.get('product'),
                    'device': fields.get('device'), 'transport_id': fields.get('transport_id'), 'line': ' '.join(s.split())})
    return out


def fingerprint(devices):
    return hashlib.sha256('\n'.join(sorted(d['line'] for d in devices)).encode('utf-8')).hexdigest()


def read_devices():
    code, out, err = adb(['devices', '-l'])
    if code != 0:
        return None, f'ERROR: adb devices -l failed: {err.strip() or code}'
    return parse_devices(out), None


def show(devices):
    return '\n'.join(f'  {d["serial"]}  [{d["state"]}]  model={d["model"] or "-"}' for d in devices) or '  (no device lines)'


def decide(devices, method, serial=None, artemis_confirmed=False):
    """Return (ok, chosen device or None, reason). Ambiguity is always a STOP."""
    ready = [d for d in devices if d['state'] == 'device']
    if method == 'c':
        if len(devices) != 1:
            return False, None, (f'method (c) needs exactly one line in adb devices -l; found {len(devices)}. '
                                 f'Disconnect the extra devices, or use method (a) with artemis-adb select_device.')
        d = devices[0]
        if d['state'] != 'device':
            return False, None, f'the only line is in state "{d["state"]}", not "device".'
        if serial and d['serial'] != serial:
            return False, None, f'the only device is {d["serial"]}, not the requested {serial}.'
        return True, d, 'method (c): exactly one line, state device'
    if method == 'a':
        if not serial:
            return False, None, 'method (a) needs --serial (the device artemis-adb select_device confirmed).'
        if not artemis_confirmed:
            return False, None, ('method (a) needs --artemis-confirmed: run artemis-adb list_devices and select_device '
                                 'first and check that they confirm this serial in state device.')
        hit = [d for d in devices if d['serial'] == serial]
        if len(hit) != 1:
            return False, None, f'{serial} appears {len(hit)} times in adb devices -l.'
        if hit[0]['state'] != 'device':
            return False, None, f'{serial} is in state "{hit[0]["state"]}", not "device".'
        return True, hit[0], f'method (a): artemis-adb confirmed {serial}; adb shows it in state device ({len(ready)} ready device(s) in total)'
    return False, None, f'unknown method {method!r}; accepted proof is method (a) or (c) only.'


def artemis_info(artemis_dir):
    info = {'artemis_dir_given': bool(artemis_dir), 'artemis_commit': 'UNKNOWN', 'artemis_worktree_modified': 'UNKNOWN',
            'adbutils_version': 'UNKNOWN'}
    if not artemis_dir or not os.path.isdir(artemis_dir):
        return info
    env = dict(os.environ, GIT_OPTIONAL_LOCKS='0')
    try:
        r = subprocess.run(['git', '-C', artemis_dir, 'rev-parse', 'HEAD'], capture_output=True, env=env)
        if r.returncode == 0:
            info['artemis_commit'] = r.stdout.decode().strip()
            s = subprocess.run(['git', '-C', artemis_dir, 'status', '--porcelain'], capture_output=True, env=env)
            if s.returncode == 0:
                info['artemis_worktree_modified'] = bool(s.stdout.strip())
    except FileNotFoundError:
        pass
    pats = [os.path.join(artemis_dir, '.venv', 'Lib', 'site-packages', 'adbutils-*.dist-info'),
            os.path.join(artemis_dir, '.venv', 'lib', 'python*', 'site-packages', 'adbutils-*.dist-info')]
    hits = sorted(p for pat in pats for p in glob.glob(pat))
    if hits:
        info['adbutils_version'] = os.path.basename(hits[-1])[len('adbutils-'):-len('.dist-info')]
    return info


def env_pin_keys(root):
    """Key names (never values) of device pins in the project-root .env."""
    p = os.path.join(root, '.env')
    if not os.path.isfile(p):
        return []
    with open(p, encoding='utf-8', errors='replace') as f:
        keys = [l.split('=', 1)[0].strip().removeprefix('export ').strip() for l in f if '=' in l and not l.lstrip().startswith('#')]
    return [k for k in PIN_KEYS if k in keys]


def state_path(qa_dir):
    return os.path.join(qa_dir, 'device_state.json')


def check_qa_dir(qa_dir, profile, root):
    runs = init_run.runs_dir(profile)
    envs = '|'.join(re.escape(e) for e in profile['environments']['targets'])
    if qa_dir != f'{runs}/_staging' and not re.fullmatch(rf'{re.escape(runs)}/run-\d{{4}}-\d{{2}}-\d{{2}}-({envs})', qa_dir):
        return f'ERROR: --qa-dir "{qa_dir}" must be {runs}/_staging or {runs}/run-YYYY-MM-DD-<env>.'
    try:
        init_run.ensure_ignored(root, runs)
    except SystemExit as e:
        return f'ERROR: runs folder not confirmed git-ignored (exit {e.code}).'
    return None


def cmd_full(a, profile):
    qa_dir = a.qa_dir.replace('\\', '/').rstrip('/')
    err = check_qa_dir(qa_dir, profile, a.root)
    if err:
        print(err, file=sys.stderr)
        return 2
    devices, err = read_devices()
    if err:
        print(err, file=sys.stderr)
        return 2
    pins = env_pin_keys(a.root)
    if pins:
        print(f'WARNING: the project-root .env names {", ".join(pins)} (values not shown). It can pin ARTEMIS to a device; '
              f'tell the user and make sure it names the target device.')
    ok, dev, reason = decide(devices, a.method, a.serial, a.artemis_confirmed)
    if not ok:
        print(f'STOP: device not proven - {reason}\nadb devices -l:\n{show(devices)}\n'
              f'Never assume the first device is the intended one. Ask the user which device to use.', file=sys.stderr)
        return 3
    env_serial = os.environ.get('ANDROID_SERIAL')
    if env_serial and env_serial != dev['serial']:
        print(f'STOP: ANDROID_SERIAL={env_serial} differs from the verified device {dev["serial"]}. Fix it first.', file=sys.stderr)
        return 3
    state = {'serial': dev['serial'], 'model': dev['model'], 'product': dev['product'], 'method': a.method,
             'reason': reason, 'fingerprint': fingerprint(devices), 'device_lines': len(devices),
             'verified_at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
             **artemis_info(a.artemis_dir or os.environ.get('ARTEMIS_HOME')),
             'note': 'Pass this serial as device_serial to mobile_get_device_state; its success does not prove the action target.'}
    os.makedirs(qa_dir, exist_ok=True)
    with open(state_path(qa_dir), 'w', encoding='utf-8') as f:
        json.dump(state, f, indent=2)
    print(f'DEVICE OK: {dev["serial"]} ({dev["model"] or "model unknown"}) - {reason}. Saved {state_path(qa_dir)}.')
    return 0


def load_state(qa_dir):
    p = state_path(qa_dir)
    if not os.path.isfile(p):
        return None
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def cmd_quick(a, profile):
    qa_dir = a.qa_dir.replace('\\', '/').rstrip('/')
    st = load_state(qa_dir)
    if not st:
        print(f'STOP: no {state_path(qa_dir)}. Run the full device check first.', file=sys.stderr)
        return 3
    devices, err = read_devices()
    if err:
        print(err, file=sys.stderr)
        return 3
    fp = fingerprint(devices)
    hit = [d for d in devices if d['serial'] == st['serial'] and d['state'] == 'device']
    env_serial = os.environ.get('ANDROID_SERIAL')
    if fp != st['fingerprint'] or len(hit) != 1 or (env_serial and env_serial != st['serial']):
        print(f'STOP: device check changed (fingerprint {"same" if fp == st["fingerprint"] else "changed"}, '
              f'{st["serial"]} {"ready" if hit else "not ready"}). Run the full device check again.\n{show(devices)}', file=sys.stderr)
        return 3
    print(f'DEVICE QUICK CHECK OK: {st["serial"]} (fingerprint unchanged)')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='Device gate (read-only adb)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('list')
    f = sub.add_parser('full')
    f.add_argument('--method', choices=['a', 'c'], required=True)
    f.add_argument('--serial')
    f.add_argument('--artemis-confirmed', action='store_true')
    f.add_argument('--artemis-dir')
    f.add_argument('--qa-dir', required=True)
    qa_profile.add_profile_args(f)
    q = sub.add_parser('quick')
    q.add_argument('--qa-dir', required=True)
    qa_profile.add_profile_args(q)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if a.cmd == 'list':
        devices, err = read_devices()
        if err:
            print(err, file=sys.stderr)
            return 2
        print(f'{len(devices)} line(s); fingerprint {fingerprint(devices)[:16]}\n{show(devices)}')
        return 0
    try:
        profile = qa_profile.profile_from_args(a)
    except qa_profile.ProfileError as e:
        print('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in e.problems), file=sys.stderr)
        return 2
    return cmd_full(a, profile) if a.cmd == 'full' else cmd_quick(a, profile)


if __name__ == '__main__':
    sys.exit(main())
