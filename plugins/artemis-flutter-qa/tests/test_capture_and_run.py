"""Tests for the capture adapter (capture/pretty_dio.py), init_run.py and collect_api_log.py.

Generic data only. No device and no real adb: collect_api_log.adb is replaced by a fake in-process.
init_run tests need git (a temporary repository is created); they are skipped, not passed, without it.
"""
import argparse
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
SKILL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SKILL, 'scripts'))
sys.path.insert(0, HERE)
import qa_profile as qp  # noqa: E402
import init_run  # noqa: E402
import collect_api_log  # noqa: E402
from capture import pretty_dio  # noqa: E402
from test_qa_profile import base_profile, to_toml, write  # noqa: E402

TL, SIDE, BL, HDR, REQ = chr(0x2554), chr(0x2551), chr(0x255A), chr(0x255F), chr(0x2563)
P = '12-10 10:00:00.100 I/flutter ( 4242): '


def req(method, url, headers=(), body=None):
    out = [f'{P}{TL}{REQ} Request {SIDE} {method} ', f'{P}{SIDE}  {url}', f'{P}{BL}' + '=' * 10,
           f'{P}{TL} Headers ']
    out += [f'{P}{HDR} {k}: {v}' for k, v in headers]
    out.append(f'{P}{BL}' + '=' * 10)
    if body:
        out += [f'{P}{TL} Body', f'{P}{SIDE} {body}', f'{P}{BL}' + '=' * 10]
    return out


def res(method, url, status, ms, body=None):
    out = [f'{P}{TL}{REQ} Response {SIDE} {method} {SIDE} Status: {status} OK  {SIDE} Time: {ms} ms',
           f'{P}{SIDE}  {url}', f'{P}{BL}' + '=' * 10]
    if body:
        out += [f'{P}{TL} Body', f'{P}{SIDE} {body}', f'{P}{BL}' + '=' * 10]
    return out


UAT = 'https://uat-api.example.net:8001/api/v1/Account/Login?x=1'
LOG = (
    req('POST', UAT, [('Accept-Language', 'ar'), ('X-Tenant-Id', '7'), ('Authorization', 'Bearer abcdefghijklmnop'),
                      ('firebaseDeviceId', 'dev123')], '{ "userName": "qa", "password": "Secret123" }')
    + res('POST', UAT, 200, 345, '{ "success": true, "result": { "accessToken": "eyJhbGciOi.eyJzdWIi.c2lnbmF0dXJl" } }')
    + req('GET', 'https://uat-api.example.net:8001/api/v1/Items', [('Accept-Language', 'ar')])
    + res('GET', 'https://uat-api.example.net:8001/api/v1/Items', 200, 6100, '{ "success": false, "result": null }')
    + ['12-10 10:00:01.000 E/flutter ( 4242): [ERROR] Unhandled Exception: type \'Null\' is not a subtype of type \'String\'']
)
PROD_LOG = req('GET', 'https://API.example.com/api/v1/Home', [])
UNKNOWN_LOG = req('GET', 'https://other.example.net/api', []) + res('GET', 'https://other.example.net/api', 500, 20)
IGNORED_LOG = req('GET', 'https://cms.example.net/media', []) + res('GET', 'https://cms.example.net/media', 200, 10)


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def lines(*blocks):
    return [l + '\n' for b in blocks for l in b]


class Adapter(unittest.TestCase):
    def setUp(self):
        self.prof = base_profile()
        self.prof['capture']['keep_headers'] = ['accept-language', 'x-tenant-id']
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_parse_pairs_filters_and_redacts(self):
        calls, errors, text = pretty_dio.run(lines(LOG), self.tmp, self.prof)
        self.assertEqual(len(calls), 2)
        c = calls[0]
        self.assertEqual((c['method'], c['host'], c['path'], c['status'], c['ms'], c['accept_language']),
                         ('POST', 'uat-api.example.net:8001', '/api/v1/Account/Login', 200, 345, 'ar'))
        self.assertEqual(c['headers'], {'Accept-Language': 'ar', 'X-Tenant-Id': '7'})
        written = read(os.path.join(self.tmp, 'api.json')) + \
            read(os.path.join(self.tmp, 'api.log'))
        for secret in ('Secret123', 'abcdefghijklmnop', 'eyJ', 'dev123', 'Authorization'):
            self.assertNotIn(secret, written)
        self.assertIn('<redacted>', c['request_body'])
        self.assertEqual(len(errors), 1)
        self.assertIn('<-- success:false', '\n'.join(text))     # success:false wins over result null
        self.assertEqual(json.loads(read(os.path.join(self.tmp, 'api.json')))['flutter_errors'], errors)

    def test_no_response_request_is_kept(self):
        calls, _, _ = pretty_dio.run(lines(PROD_LOG), self.tmp, self.prof)
        self.assertEqual(len(calls), 1)
        self.assertTrue(calls[0]['no_response'])
        self.assertEqual(calls[0]['status'], 0)

    def test_host_warnings(self):
        _, _, text = pretty_dio.run(lines(LOG, PROD_LOG, UNKNOWN_LOG, IGNORED_LOG), self.tmp, self.prof)
        text = '\n'.join(text)
        self.assertIn('STOP: production host example.com detected. Do not continue testing.', text)
        self.assertIn('UNKNOWN HOST: other.example.net is not an environment in the profile.', text)
        self.assertNotIn('cms.example.net is not', text)
        self.assertNotIn('uat-api.example.net:8001 is not', text)

    def test_no_calls_warning(self):
        _, _, text = pretty_dio.run(['nothing here\n'], self.tmp, self.prof)
        self.assertIn('WARNING: 0 API calls parsed', '\n'.join(text))

    def test_cli_profile_problem_writes_nothing(self):
        bad = os.path.join(self.tmp, 'bad.toml')
        d = base_profile()
        d['environments']['production_hosts'] = []
        write(bad, to_toml(d))
        logf = os.path.join(self.tmp, 'log.txt')
        write(logf, ''.join(lines(LOG)))
        out = os.path.join(self.tmp, 'out')
        with contextlib.redirect_stdout(io.StringIO()):
            code = pretty_dio.main(['--file', logf, '--out', out, '--profile', bad])
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(out))


def git_available():
    try:
        return subprocess.run(['git', '--version'], capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


class RunFolderBase(unittest.TestCase):
    """A temporary project with a git repo, .gitignore = qa/, and .qa/project.toml."""
    ignore = 'qa/\n'

    def setUp(self):
        if not git_available():
            self.skipTest('git not available (NOT RUN)')
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(self.root)
        subprocess.run(['git', 'init', '-q'], check=True, env=dict(os.environ, GIT_OPTIONAL_LOCKS='0'))
        write('.gitignore', self.ignore)
        write(os.path.join('.qa', 'project.toml'), to_toml(base_profile()))
        self.prof = qp.load_profile()

    def capture(self, folder, *hosts, tenant=None):
        calls = [{'host': h, 'headers': ({'X-Tenant-Id': tenant} if tenant else {})} for h in hosts]
        write(os.path.join(folder, 'api.json'), json.dumps({'calls': calls}))

    def init(self, *argv):
        err = io.StringIO()
        out = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            try:
                code = init_run.main(list(argv))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue() + err.getvalue()


class InitRun(RunFolderBase):
    def test_create_uat(self):
        self.capture('qa/_staging/evidence/ENV-CHECK', 'uat-api.example.net:8001', 'cms.example.net', tenant='7')
        code, out = self.init('create', '--date', '2026-01-02')
        self.assertEqual(code, 0, out)
        self.assertIn('export QA_DIR=qa/run-2026-01-02-uat', out)
        meta = json.loads(read('qa/run-2026-01-02-uat/run_env.json'))
        self.assertEqual((meta['environment'], meta['api_hosts'], meta['tenant_ids'], meta['host_rule']),
                         ('uat', ['uat-api.example.net:8001'], ['7'], 'R'))
        self.assertTrue(os.path.isfile('qa/run-2026-01-02-uat/evidence/ENV-CHECK/api.json'))
        self.assertFalse(os.path.exists('qa/_staging'))

    def test_production_unknown_mixed(self):
        for hosts, code in ((('api.example.com',), 4), (('other.example.net',), 3),
                            (('uat-api.example.net', 'staging.example.net'), 3), (('cms.example.net',), 3)):
            with self.subTest(hosts=hosts):
                self.capture('qa/_staging/evidence/ENV-CHECK', *hosts)
                got, out = self.init('create', '--date', '2026-01-02')
                self.assertEqual(got, code, out)
                self.assertFalse(os.path.exists('qa/run-2026-01-02-uat'))

    def test_requires_approval(self):
        self.capture('qa/_staging/evidence/ENV-CHECK', 'staging.example.net')
        code, out = self.init('create', '--date', '2026-01-02')
        self.assertEqual(code, 3, out)
        self.assertIn('--env-approved staging', out)
        self.assertFalse(os.path.exists('qa/run-2026-01-02-staging'))
        code, out = self.init('create', '--date', '2026-01-02', '--env-approved', 'uat')
        self.assertEqual(code, 3, out)
        code, out = self.init('create', '--date', '2026-01-02', '--env-approved', 'staging')
        self.assertEqual(code, 0, out)
        self.assertTrue(json.loads(read('qa/run-2026-01-02-staging/run_env.json'))['environment_approved_for_run'])

    def test_existing_run_and_resume(self):
        os.makedirs('qa/run-2026-01-02-uat')
        self.capture('qa/_staging/evidence/ENV-CHECK', 'uat-api.example.net')
        code, out = self.init('create', '--date', '2026-01-02')
        self.assertEqual(code, 3, out)
        code, out = self.init('create', '--date', '2026-01-02', '--resume')
        self.assertEqual(code, 0, out)

    def test_bad_date_and_missing_capture(self):
        code, _ = self.init('create')
        self.assertEqual(code, 2)
        self.capture('qa/_staging/evidence/ENV-CHECK', 'uat-api.example.net')
        code, _ = self.init('create', '--date', '02-01-2026')
        self.assertEqual(code, 2)

    def test_check(self):
        self.capture('qa/_staging/evidence/ENV-CHECK', 'uat-api.example.net')
        self.assertEqual(self.init('create', '--date', '2026-01-02')[0], 0)
        run = 'qa/run-2026-01-02-uat'
        for hosts, code in ((('uat-api.example.net:8001', 'cms.example.net'), 0), (('staging.example.net',), 3),
                            (('other.example.net',), 3), (('www.example.com',), 4)):
            with self.subTest(hosts=hosts):
                self.capture(f'{run}/evidence/TC-1', *hosts)
                got, out = self.init('check', run, f'{run}/evidence/TC-1')
                self.assertEqual(got, code, out)


class InitRunNotIgnored(RunFolderBase):
    ignore = 'build/\n'

    def test_create_refused_when_runs_dir_not_ignored(self):
        self.capture('qa/_staging/evidence/ENV-CHECK', 'uat-api.example.net')
        code, out = self.init('create', '--date', '2026-01-02')
        self.assertEqual(code, 2, out)
        self.assertIn('not confirmed git-ignored', out)
        self.assertFalse(os.path.exists('qa/run-2026-01-02-uat'))


class FakeAdb:
    def __init__(self, devices='List of devices attached\nemulator-5554\tdevice\n', log=''):
        self.devices, self.log, self.calls = devices, log, []

    def __call__(self, args):
        self.calls.append(list(args))
        if args == ['devices']:
            return 0, self.devices.encode(), ''
        if args[-2:] == ['logcat', '-c']:
            return 0, b'', ''
        if args[-4:] == ['logcat', '-d', '-v', 'time']:
            return 0, self.log.encode('utf-8'), ''
        raise AssertionError(f'unexpected adb command {args}')


class Collect(RunFolderBase):
    def setUp(self):
        super().setUp()
        for var in ('ANDROID_SERIAL', 'ARTEMIS_DEVICE_ID', 'QA_DIR'):
            if var in os.environ:
                self.addCleanup(os.environ.__setitem__, var, os.environ.pop(var))
        self.orig = collect_api_log.adb
        self.addCleanup(setattr, collect_api_log, 'adb', self.orig)

    def verified(self, qa_dir, serial='emulator-5554'):
        write(os.path.join(qa_dir, 'device_state.json'), json.dumps({'serial': serial, 'method': 'c'}))

    def collect(self, fake, *argv):
        collect_api_log.adb = fake
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = collect_api_log.main(list(argv))
        return code, out.getvalue() + err.getvalue()

    def test_start_and_staging_then_run(self):
        fake = FakeAdb(log=''.join(lines(LOG)))
        self.verified('qa/_staging')
        self.assertEqual(self.collect(fake, 'start', '--qa-dir', 'qa/_staging')[0], 0)
        code, out = self.collect(fake, 'stop', 'ENV-CHECK', '--qa-dir', 'qa/_staging')
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile('qa/_staging/evidence/ENV-CHECK/api.json'))
        self.assertEqual(self.init('create', '--date', '2026-01-02')[0], 0)
        self.assertTrue(os.path.isfile('qa/run-2026-01-02-uat/device_state.json'))   # moved with the run
        code, out = self.collect(fake, 'stop', 'TC-01', '--qa-dir', 'qa/run-2026-01-02-uat')
        self.assertEqual(code, 0, out)
        self.assertIn('Environment check: OK (uat)', out)
        self.assertEqual(fake.calls, [['-s', 'emulator-5554', 'logcat', '-c']] + [['-s', 'emulator-5554', 'logcat', '-d', '-v', 'time']] * 2)

    def test_environment_change_is_reported(self):
        self.capture('qa/_staging/evidence/ENV-CHECK', 'uat-api.example.net')
        self.assertEqual(self.init('create', '--date', '2026-01-02')[0], 0)
        self.verified('qa/run-2026-01-02-uat')
        code, out = self.collect(FakeAdb(log=''.join(lines(PROD_LOG))), 'stop', 'TC-02', '--qa-dir', 'qa/run-2026-01-02-uat')
        self.assertEqual(code, 4, out)
        self.assertIn('STOP: production host', out)

    def test_device_must_be_the_verified_one(self):
        fake = FakeAdb()
        code, out = self.collect(fake, 'start', '--qa-dir', 'qa/_staging')
        self.assertEqual(code, 2)
        self.assertIn('device_gate.py full', out)
        self.verified('qa/_staging', 'R58M')
        self.assertEqual(self.collect(fake, 'start', '--qa-dir', 'qa/_staging', '--serial', 'emulator-5554')[0], 2)
        os.environ['ANDROID_SERIAL'] = 'emulator-5554'
        self.addCleanup(os.environ.pop, 'ANDROID_SERIAL', None)
        code, out = self.collect(fake, 'start', '--qa-dir', 'qa/_staging')
        self.assertEqual(code, 2)
        self.assertIn('ANDROID_SERIAL', out)
        os.environ['ANDROID_SERIAL'] = 'R58M'
        self.assertEqual(self.collect(fake, 'start', '--qa-dir', 'qa/_staging')[0], 0)
        self.assertEqual(fake.calls, [['-s', 'R58M', 'logcat', '-c']])

    def test_usage_and_qa_dir_problems(self):
        fake = FakeAdb(log=''.join(lines(LOG)))
        self.verified('qa/_staging')
        self.assertEqual(self.collect(fake, 'stop')[0], 1)
        self.assertEqual(self.collect(fake, 'stop', '../x', '--qa-dir', 'qa/_staging')[0], 1)
        self.assertEqual(self.collect(fake, 'stop', 'TC-1')[0], 2)
        self.assertEqual(self.collect(fake, 'start')[0], 2)
        self.assertEqual(self.collect(fake, 'stop', 'TC-1', '--qa-dir', 'qa/run-2026-01-02-prod')[0], 2)
        self.assertEqual(self.collect(fake, 'stop', 'TC-1', '--qa-dir', 'other/_staging')[0], 2)
        self.assertEqual(fake.calls, [])

    def test_adapter_none_stops(self):
        d = base_profile()
        d['capture']['adapter'] = 'none'
        write(os.path.join('.qa', 'project.toml'), to_toml(d))
        self.verified('qa/_staging')
        fake = FakeAdb()
        code, out = self.collect(fake, 'start', '--qa-dir', 'qa/_staging')
        self.assertEqual(code, 2)
        self.assertEqual(fake.calls, [])


if __name__ == '__main__':
    unittest.main()
