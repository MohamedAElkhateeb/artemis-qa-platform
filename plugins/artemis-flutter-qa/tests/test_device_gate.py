"""Tests for scripts/device_gate.py. No device and no real adb: device_gate.adb is replaced in-process.
Every ambiguous case must be a STOP."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'scripts'))
sys.path.insert(0, HERE)
import device_gate as dg  # noqa: E402
from test_capture_and_run import RunFolderBase, git_available  # noqa: E402
from test_qa_profile import write  # noqa: E402

H = 'List of devices attached\n'
EMU = 'emulator-5554          device product:sdk_gphone64 model:sdk_gphone64_x86_64 device:emu64xa transport_id:1\n'
PHONE = 'R58M123                device usb:1-1 product:a52q model:SM_A525F device:a52q transport_id:3\n'
UNAUTH = 'R58M123                unauthorized usb:1-1 transport_id:3\n'
OFFLINE = 'emulator-5554          offline transport_id:1\n'
NOPERM = ('0123456789ABCDEF       no permissions (user in plugdev group; are your udev rules wrong?); '
          'see [http://developer.android.com/tools/device.html] usb:1-1 transport_id:4\n')
RECOVERY = 'R58M123                recovery usb:1-1 product:a52q model:SM_A525F device:a52q transport_id:5\n'
DAEMON = '* daemon not running; starting now at tcp:5037\n* daemon started successfully\n'


class Fake:
    def __init__(self, text):
        self.text, self.calls = text, []

    def __call__(self, args):
        self.calls.append(list(args))
        if args == ['devices', '-l']:
            return 0, self.text, ''
        raise AssertionError(f'unexpected adb command {args}')


class Parse(unittest.TestCase):
    def test_states_and_fields(self):
        devs = dg.parse_devices(H + DAEMON + EMU + UNAUTH + NOPERM + OFFLINE + RECOVERY + '\n')
        self.assertEqual([(d['serial'], d['state']) for d in devs][:3],
                         [('emulator-5554', 'device'), ('R58M123', 'unauthorized'), ('0123456789ABCDEF', devs[2]['state'])])
        self.assertTrue(devs[2]['state'].startswith('no permissions'))
        self.assertEqual([d['state'] for d in devs[3:]], ['offline', 'recovery'])
        self.assertEqual(devs[0]['model'], 'sdk_gphone64_x86_64')
        self.assertEqual(dg.parse_devices(H), [])

    def test_fingerprint_changes_with_any_line(self):
        a = dg.fingerprint(dg.parse_devices(H + EMU))
        self.assertEqual(a, dg.fingerprint(dg.parse_devices(H + DAEMON + EMU)))
        self.assertNotEqual(a, dg.fingerprint(dg.parse_devices(H + EMU + UNAUTH)))
        self.assertNotEqual(a, dg.fingerprint(dg.parse_devices(H + EMU.replace('transport_id:1', 'transport_id:2'))))


class Decide(unittest.TestCase):
    def run_decide(self, text, method, serial=None, confirmed=False):
        return dg.decide(dg.parse_devices(text), method, serial, confirmed)

    def test_method_c(self):
        cases = [(H, False), (H + EMU, True), (H + DAEMON + EMU, True), (H + EMU + PHONE, False), (H + UNAUTH, False),
                 (H + OFFLINE, False), (H + NOPERM, False), (H + RECOVERY, False), (H + EMU + UNAUTH, False),
                 (H + EMU + OFFLINE.replace('emulator-5554', 'emulator-5556'), False)]
        for text, ok in cases:
            with self.subTest(text=text):
                self.assertEqual(self.run_decide(text, 'c')[0], ok)
        self.assertFalse(self.run_decide(H + EMU, 'c', serial='R58M123')[0])
        self.assertTrue(self.run_decide(H + EMU, 'c', serial='emulator-5554')[0])

    def test_method_a(self):
        self.assertTrue(self.run_decide(H + EMU + PHONE, 'a', 'R58M123', True)[0])
        self.assertTrue(self.run_decide(H + EMU + UNAUTH.replace('R58M123', 'X1'), 'a', 'emulator-5554', True)[0])
        self.assertFalse(self.run_decide(H + EMU + PHONE, 'a', 'R58M123', False)[0])      # not confirmed by artemis-adb
        self.assertFalse(self.run_decide(H + EMU + PHONE, 'a', None, True)[0])            # no serial
        self.assertFalse(self.run_decide(H + EMU, 'a', 'R58M123', True)[0])                # pin not present
        self.assertFalse(self.run_decide(H + EMU + UNAUTH, 'a', 'R58M123', True)[0])       # present but unauthorized
        self.assertFalse(self.run_decide(H + EMU + EMU, 'a', 'emulator-5554', True)[0])    # listed twice

    def test_method_b_is_not_accepted(self):
        self.assertFalse(dg.decide(dg.parse_devices(H + EMU), 'b', 'emulator-5554', True)[0])


class GateCommands(RunFolderBase):
    def setUp(self):
        super().setUp()
        for var in ('ANDROID_SERIAL', 'ARTEMIS_HOME'):
            if var in os.environ:
                self.addCleanup(os.environ.__setitem__, var, os.environ.pop(var))
        self.addCleanup(setattr, dg, 'adb', dg.adb)

    def gate(self, text, *argv):
        dg.adb = Fake(text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = dg.main(list(argv))
        return code, out.getvalue()

    def test_full_then_quick(self):
        code, out = self.gate(H + EMU, 'full', '--method', 'c', '--qa-dir', 'qa/_staging')
        self.assertEqual(code, 0, out)
        with open('qa/_staging/device_state.json', encoding='utf-8') as f:
            st = json.load(f)
        self.assertEqual((st['serial'], st['method'], st['model'], st['artemis_commit']),
                         ('emulator-5554', 'c', 'sdk_gphone64_x86_64', 'UNKNOWN'))
        self.assertEqual(self.gate(H + EMU, 'quick', '--qa-dir', 'qa/_staging')[0], 0)
        self.assertEqual(self.gate(H + EMU + PHONE, 'quick', '--qa-dir', 'qa/_staging')[0], 3)     # another device appeared
        self.assertEqual(self.gate(H + OFFLINE, 'quick', '--qa-dir', 'qa/_staging')[0], 3)          # device went offline
        self.assertEqual(self.gate(H, 'quick', '--qa-dir', 'qa/_staging')[0], 3)
        os.environ['ANDROID_SERIAL'] = 'R58M123'
        self.addCleanup(os.environ.pop, 'ANDROID_SERIAL', None)
        self.assertEqual(self.gate(H + EMU, 'quick', '--qa-dir', 'qa/_staging')[0], 3)

    def test_full_stops_and_writes_nothing(self):
        for text, argv in ((H + EMU + PHONE, ['--method', 'c']), (H + UNAUTH, ['--method', 'c']),
                           (H + EMU + PHONE, ['--method', 'a', '--serial', 'R58M123'])):
            with self.subTest(argv=argv):
                code, out = self.gate(text, 'full', *argv, '--qa-dir', 'qa/_staging')
                self.assertEqual(code, 3, out)
                self.assertIn('Never assume the first device', out)
                self.assertFalse(os.path.exists('qa/_staging/device_state.json'))

    def test_full_method_a(self):
        code, out = self.gate(H + EMU + PHONE, 'full', '--method', 'a', '--serial', 'R58M123', '--artemis-confirmed', '--qa-dir', 'qa/_staging')
        self.assertEqual(code, 0, out)
        self.assertIn('DEVICE OK: R58M123', out)

    def test_android_serial_mismatch_on_full(self):
        os.environ['ANDROID_SERIAL'] = 'R58M123'
        self.addCleanup(os.environ.pop, 'ANDROID_SERIAL', None)
        code, out = self.gate(H + EMU, 'full', '--method', 'c', '--qa-dir', 'qa/_staging')
        self.assertEqual(code, 3, out)

    def test_qa_dir_and_ignore_rules(self):
        self.assertEqual(self.gate(H + EMU, 'full', '--method', 'c', '--qa-dir', 'elsewhere')[0], 2)
        self.assertEqual(self.gate(H + EMU, 'quick', '--qa-dir', 'qa/_staging')[0], 3)   # no state yet
        write('.gitignore', 'build/\n')
        self.assertEqual(self.gate(H + EMU, 'full', '--method', 'c', '--qa-dir', 'qa/_staging')[0], 2)

    def test_env_pin_warning_shows_key_names_only(self):
        write('.env', 'ARTEMIS_DEVICE_ID=secret-serial-1\n# ADB_DEVICE_SERIAL=x\nOTHER=1\n')
        code, out = self.gate(H + EMU, 'full', '--method', 'c', '--qa-dir', 'qa/_staging')
        self.assertEqual(code, 0, out)
        warn = [l for l in out.splitlines() if l.startswith('WARNING')]
        self.assertEqual(len(warn), 1)
        self.assertIn('ARTEMIS_DEVICE_ID', warn[0])
        self.assertNotIn('ADB_DEVICE_SERIAL', warn[0])
        self.assertNotIn('secret-serial-1', out)

    def test_list(self):
        code, out = self.gate(H + EMU + UNAUTH, 'list')
        self.assertEqual(code, 0)
        self.assertIn('2 line(s)', out)
        self.assertIn('[unauthorized]', out)


class ArtemisInfo(unittest.TestCase):
    def test_unknown_without_dir(self):
        self.assertEqual(dg.artemis_info(None)['artemis_commit'], 'UNKNOWN')

    def test_version_commit_and_dirty(self):
        if not git_available():
            self.skipTest('git not available (NOT RUN)')
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, '.venv', 'Lib', 'site-packages', 'adbutils-2.8.0.dist-info'))
        info = dg.artemis_info(d)
        self.assertEqual((info['adbutils_version'], info['artemis_commit']), ('2.8.0', 'UNKNOWN'))
        env = dict(os.environ, GIT_OPTIONAL_LOCKS='0')
        subprocess.run(['git', 'init', '-q'], cwd=d, check=True, env=env)
        write(os.path.join(d, '.gitignore'), '.venv/\n')
        subprocess.run(['git', 'add', '.gitignore'], cwd=d, check=True, env=env)
        subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', '-c', 'commit.gpgsign=false',
                        'commit', '-q', '-m', 'x'], cwd=d, check=True, env=env)
        info = dg.artemis_info(d)
        self.assertEqual(len(info['artemis_commit']), 40)
        self.assertIs(info['artemis_worktree_modified'], False)
        write(os.path.join(d, 'new.txt'), 'x')
        self.assertIs(dg.artemis_info(d)['artemis_worktree_modified'], True)


if __name__ == '__main__':
    unittest.main()
