"""React Native support: the app logger (react-native/artemisHttpLogger.js), its capture adapter
(scripts/capture/rn_http.py), project discovery and the framework rules.

fixtures/react_native/logcat.txt was recorded by fixtures/react_native/record_logcat.py: the real logger running
in Chrome against a real XMLHttpRequest, with axios 1.x and with the blob and json response types that fetch()
uses in React Native. All values are synthetic. The JS tests run the logger under Node with a stand-in
XMLHttpRequest and are skipped when Node is not installed.
"""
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
import api_query  # noqa: E402
import append_result  # noqa: E402
import capture  # noqa: E402
import discover_project  # noqa: E402
import qa_profile as qp  # noqa: E402
import redact  # noqa: E402
from capture import rn_http  # noqa: E402
from test_qa_profile import base_profile  # noqa: E402

LOGCAT = os.path.join(HERE, 'fixtures', 'react_native', 'logcat.txt')
LOGGER = os.path.join(SKILL, 'react-native', 'artemisHttpLogger.js')
RN_APP = os.path.join(HERE, 'fixtures', 'rn_app')
SECRETS = ('PAYLOADzz', 'REFRESHzz', 'SESSIONzz9', 'LISTzz1', 'URLTOKzz', 'two words', '4821', 'BEARERzz77',
           'HEADERKEYzz', 'SIGNzz')
BOX = '\U0001F4E6'


def rn_profile():
    p = base_profile()
    p['project']['framework'] = 'react_native'
    p['capture'] = {'adapter': 'rn_http', 'keep_headers': ['content-type', 'accept-language', 'x-api-key']}
    p['build'].pop('flutter_version', None)
    return p


def recorded():
    with open(LOGCAT, encoding='utf-8') as f:
        return f.readlines()


class Capture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calls, cls.errors, cls.problems = rn_http.parse(recorded(), ['content-type', 'accept-language', 'x-api-key'])
        cls.by_path = {}
        for c in cls.calls:
            cls.by_path.setdefault(c['path'], []).append(c)

    def test_every_call_is_read(self):
        self.assertEqual(self.problems, [])
        self.assertEqual([c['path'] for c in self.calls],
                         ['/api/login', '/api/orders', '/api/orders/1042', '/api/fail', '/api/huge', '/api/slow',
                          '/api/down', '/api/upload', '/api/orders/1042', '/api/orders/1042'])

    def test_status_time_and_failures(self):
        login = self.by_path['/api/login'][0]
        self.assertEqual((login['method'], login['status'], login['accept_language']), ('POST', 200, 'ar'))
        self.assertIsInstance(login['ms'], int)
        self.assertEqual(self.by_path['/api/fail'][0]['status'], 500)
        self.assertEqual(self.by_path['/api/fail'][0]['response_body'], 'Internal error at /api/fail')
        self.assertEqual((self.by_path['/api/slow'][0]['status'], self.by_path['/api/slow'][0]['error']), (0, 'timeout'))
        self.assertEqual((self.by_path['/api/down'][0]['status'], self.by_path['/api/down'][0]['error']), (0, 'network error'))

    def test_no_secret_survives(self):
        text = json.dumps([self.calls, self.errors], ensure_ascii=False)
        for s in SECRETS:
            self.assertNotIn(s, text)
        login = self.by_path['/api/login'][0]
        self.assertEqual(login['headers']['x-api-key'], redact.MARK)
        self.assertEqual(json.loads(login['response_body'])['user']['name'], 'Mona')
        self.assertIn('page=2', self.by_path['/api/orders'][0]['url'])

    def test_long_body_across_log_lines(self):
        orders = json.loads(self.by_path['/api/orders'][0]['response_body'])['result']
        self.assertEqual(len(orders), 60)
        self.assertEqual(orders[-1]['note'], f'Caf\u00e9 order 983 {BOX * 3} livr\u00e9e')

    def test_fetch_style_response_types(self):
        for c in self.by_path['/api/orders/1042']:
            self.assertIsNone(json.loads(c['response_body'])['result']['totalWithVat'])

    def test_cut_bodies_and_form_data(self):
        huge = self.by_path['/api/huge'][0]['response_body']
        self.assertTrue(huge.endswith('maxBody setting]'))
        self.assertLess(len(huge), 70000)
        self.assertTrue(self.by_path['/api/upload'][0]['request_body'].startswith('[FormData'))

    def test_js_errors(self):
        self.assertEqual(len(self.errors), 2)
        self.assertIn('order.total.toFixed', self.errors[0])
        self.assertIn("Cannot read property 'map'", self.errors[1])

    def test_missing_part_is_reported_not_guessed(self):
        lines = [x for x in recorded() if '|2|6|' not in x]
        calls, _, problems = rn_http.parse(lines, [])
        self.assertEqual(len(calls), 9)
        self.assertEqual(len(problems), 1)
        self.assertIn('5 of 6 log parts', problems[0])

    def test_evidence_files_and_read_back(self):
        out = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, out, True)
        _, _, text = rn_http.run(recorded(), out, rn_profile())
        self.assertTrue(text[0].startswith('API calls: 10 | JS errors: 2'))
        self.assertTrue(any(t.startswith('UNKNOWN HOST: 127.0.0.1') for t in text))
        with open(os.path.join(out, 'api.json'), encoding='utf-8') as f:
            data = json.load(f)
        self.assertEqual(sorted(data), ['app_errors', 'calls'])
        self.assertEqual(redact.redact_capture(data), data, 'redacting again must change nothing')
        self.assertEqual(len(api_query.load(out)), 10)
        with open(os.path.join(out, 'api.log'), encoding='utf-8') as f:
            log = f.read()
        self.assertIn('JS ERR: TypeError', log)
        for s in SECRETS:
            self.assertNotIn(s, log)

    def test_no_calls_hint(self):
        out = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, out, True)
        _, _, text = rn_http.run(['12-18 10:00:00.000 I/ReactNativeJS( 1): hello\n'], out, rn_profile())
        self.assertTrue(any('installArtemisHttpLogger()' in t for t in text))


class RedactJson(unittest.TestCase):
    def test_by_key(self):
        data = {'password': 'a b', 'otp': 1234, 'tokens': ['x', 'y'], 'auth': {'refreshToken': 'r'}, 'accessToken': None,
                'hasToken': True, 'name': 'Mona', 'link': 'https://h.example/r?token=T9&lang=ar', 'jwt': ''}
        out = redact.redact_json(data)
        self.assertEqual(out['password'], redact.MARK)
        self.assertEqual(out['otp'], redact.MARK)
        self.assertEqual(out['tokens'], redact.MARK)
        self.assertEqual(out['auth']['refreshToken'], redact.MARK)
        self.assertEqual((out['accessToken'], out['hasToken'], out['name'], out['jwt']), (None, True, 'Mona', ''))
        self.assertNotIn('T9', out['link'])
        self.assertIn('lang=ar', out['link'])


class Profile(unittest.TestCase):
    def test_react_native_profile(self):
        self.assertEqual(qp.validate(rn_profile()), [])
        self.assertEqual((qp.framework(rn_profile()), qp.app_owner(rn_profile())), ('react_native', 'React Native'))
        self.assertEqual((qp.framework(base_profile()), qp.app_owner(base_profile())), ('flutter', 'Flutter'))

    def test_adapter_must_match_the_framework(self):
        p = rn_profile()
        p['capture']['adapter'] = 'pretty_dio'
        self.assertTrue(any('does not read a React Native app' in x for x in qp.validate(p)))
        f = base_profile()
        f['capture']['adapter'] = 'rn_http'
        self.assertTrue(any('does not read a Flutter app' in x for x in qp.validate(f)))
        p['capture']['adapter'] = 'none'
        self.assertEqual(qp.validate(p), [])

    def test_adapters(self):
        self.assertIs(capture.load('rn_http'), rn_http)
        self.assertIsNone(capture.load('none'))


class Owner(unittest.TestCase):
    def entry(self, owner):
        return {'id': 'TC-01', 'suite': 'Orders', 'title': 't', 'refs': ['ORD-01'], 'priority': 'High', 'status': 'BLOCKED',
                'environment': 'uat', 'preconditions': 'p', 'steps': ['s'], 'expected': 'e', 'actual': 'a', 'api': [],
                'evidence': [], 'device_executed': False, 'blocked_reason': 'r', 'owner': owner}

    def test_owner_follows_the_run_framework(self):
        defs = append_result.resolved_schema()
        self.assertEqual(append_result.entry_problems('scenario', self.entry('React Native'), defs, 'react_native'), [])
        self.assertTrue(append_result.entry_problems('scenario', self.entry('Flutter'), defs, 'react_native'))
        self.assertTrue(append_result.entry_problems('scenario', self.entry('React Native'), defs, 'flutter'))
        self.assertEqual(append_result.entry_problems('scenario', self.entry('Backend'), defs, 'react_native'), [])


class Discovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        app = os.path.join(cls.root, 'rn_app')
        shutil.copytree(RN_APP, app)
        os.makedirs(os.path.join(app, 'node_modules', 'some-lib'))
        with open(os.path.join(app, 'node_modules', 'some-lib', 'package.json'), 'w') as f:
            json.dump({'name': 'some-lib', 'dependencies': {'react-native': '*'}}, f)
        with open(os.path.join(app, 'node_modules', 'some-lib', 'index.js'), 'w') as f:
            f.write("export const x = 'https://ignored-module.example';\n")
        with open(os.path.join(app, '.env'), 'w') as f:
            f.write('API_TOKEN=never-read-value\nANDROID_SERIAL=never-read-value\n')
        cls.inv = discover_project.discover(cls.root)
        cls.app = cls.inv['apps'][0]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, True)

    def test_finds_one_react_native_app(self):
        self.assertEqual(len(self.inv['apps']), 1)
        a = self.app
        self.assertEqual((a['framework'], a['name'], a['react_native_version']), ('react_native', 'shoplite-rn', '0.81.4'))
        self.assertEqual(a['android']['application_id'], 'com.example.shoplite.rn')
        self.assertEqual(a['android']['flavors'], ['uat', 'prod'])
        self.assertEqual(a['capture_adapter_candidate'], 'rn_http')
        self.assertIn('axios', a['http_libraries'])

    def test_hosts_screens_and_endpoints(self):
        hosts = {h['host']: h for h in self.app['candidate_hosts']}
        self.assertEqual(sorted(hosts), ['api.shoplite.example', 'old-api.shoplite.example', 'uat-api.shoplite.example'])
        self.assertEqual(hosts['old-api.shoplite.example']['commented_refs'], 1)
        self.assertEqual(self.app['routes']['sample'], ['OrderDetails', 'Orders'])
        self.assertIn('api/auth/login', self.app['endpoints']['sample'])

    def test_env_values_never_read(self):
        text = json.dumps(self.inv) + discover_project.to_md(self.inv)
        self.assertNotIn('never-read-value', text)
        self.assertIn('React Native app `shoplite-rn`', discover_project.to_md(self.inv))

    def test_expo_app_id(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        with open(os.path.join(root, 'package.json'), 'w') as f:
            json.dump({'name': 'expo-shop', 'dependencies': {'expo': '~54.0.0', 'react-native': '0.81.4'}}, f)
        with open(os.path.join(root, 'app.json'), 'w') as f:
            json.dump({'expo': {'android': {'package': 'com.example.exposhop'}}}, f)
        app = discover_project.discover(root)['apps'][0]
        self.assertEqual((app['android']['application_id'], app['expo_version']), ('com.example.exposhop', '~54.0.0'))


NODE = shutil.which('node')
HARNESS = r'''
const out = [];
console.log = (s) => out.push(String(s));
let previousErr = null;
global.ErrorUtils = { handler: (e, fatal) => { previousErr = [String(e.message), fatal]; },
  getGlobalHandler() { return this.handler; }, setGlobalHandler(h) { this.handler = h; } };
const kinds = new Set();
// Event order of React Native's XMLHttpRequest.setReadyState(DONE): readystatechange, then
// abort | timeout | error | load, then loadend.
class FakeXHR {
  constructor() { this.listeners = {}; this.readyState = 0; this.responseType = ''; }
  open() {} setRequestHeader() {} send() {}
  addEventListener(t, f) { kinds.add(t); (this.listeners[t] = this.listeners[t] || []).push(f); }
  getAllResponseHeaders() { return 'content-type: application/json\r\n'; }
  finish(status, text, failure) {
    this.status = status; this.responseText = text; this.readyState = 4;
    (this.listeners.readystatechange || []).forEach(f => f());
    (this.listeners[failure || 'load'] || []).forEach(f => f());
    (this.listeners.loadend || []).forEach(f => f());
  }
}
global.XMLHttpRequest = FakeXHR;
const { installArtemisHttpLogger } = require(process.argv[1]);
const results = { disabled: installArtemisHttpLogger({ enabled: false }), first: installArtemisHttpLogger(),
                  second: installArtemisHttpLogger() };
const big = JSON.stringify({ note: 'a'.repeat(995) + '\u{1F4E6}'.repeat(400) });
let x = new FakeXHR(); x.open('post', 'https://h.example/a');
x.setRequestHeader('Authorization', 'Bearer SECRETzz'); x.setRequestHeader('Accept-Language', 'ar');
x.send(big); x.finish(200, big);
x = new FakeXHR(); x.open('GET', 'https://h.example/t'); x.send(); x.finish(0, '', 'timeout');
ErrorUtils.getGlobalHandler()(new Error('boom in render'), true);
results.previousErr = previousErr;
results.kinds = [...kinds].sort();
results.lines = out;
process.stdout.write(JSON.stringify(results));
'''


@unittest.skipUnless(NODE, 'Node.js is not installed')
class Logger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run([NODE, '-e', HARNESS, LOGGER], capture_output=True, text=True, encoding='utf-8', timeout=60)
        if r.returncode:
            raise AssertionError(r.stderr)
        cls.res = json.loads(r.stdout)

    def test_install_once_and_off_switch(self):
        self.assertEqual((self.res['disabled'], self.res['first'], self.res['second']), (False, True, False))

    def test_lines_never_split_an_emoji(self):
        for line in self.res['lines']:
            if line.startswith('ARTEMIS_HTTP|'):
                self.assertLessEqual(len(line.split('|', 5)[5]), 1000)
            for ch in line:
                self.assertFalse(0xD800 <= ord(ch) <= 0xDFFF, 'half of an emoji in a log line')

    def test_never_switches_rn_to_incremental_delivery(self):
        # In React Native a 'readystatechange' or 'progress' listener turns on chunked native delivery.
        self.assertEqual(self.res['kinds'], ['abort', 'error', 'loadend', 'timeout'])

    def test_js_errors_are_printed_and_passed_on(self):
        err = [x for x in self.res['lines'] if x.startswith('ARTEMIS_ERR|v1|')]
        self.assertEqual(len(err), 1)
        self.assertIn('fatal: Error: boom in render', err[0])
        self.assertEqual(self.res['previousErr'], ['boom in render', True])

    def test_round_trip_and_masking(self):
        lines = [f'12-18 10:00:00.000 I/ReactNativeJS( 7): {x}\n' for x in self.res['lines']]
        calls, _, problems = rn_http.parse(lines, ['accept-language'])
        self.assertEqual(problems, [])
        self.assertEqual(json.loads(calls[0]['request_body'])['note'].count(BOX), 400)
        self.assertNotIn('SECRETzz', ''.join(self.res['lines']))
        self.assertEqual((calls[0]['method'], calls[0]['accept_language']), ('POST', 'ar'))
        self.assertEqual((calls[1]['status'], calls[1]['error']), (0, 'timeout'))


FETCH_HARNESS = r'''
const out = [];
console.log = (s) => out.push(String(s));
class FakeXHR { open() {} setRequestHeader() {} send() {} addEventListener() {} getAllResponseHeaders() { return ''; } }
global.XMLHttpRequest = FakeXHR;
const NativeResponse = Response;   // Node's own Response: a real clone() with an independent body
let mode = 'native';
function nativeFetch(input) {      // like Expo's native fetch: never touches XMLHttpRequest
  if (mode === 'xhr') {            // like React Native's fetch: sends an XMLHttpRequest synchronously
    const x = new XMLHttpRequest(); x.open('GET', String(input)); x.send();
    return Promise.resolve(new NativeResponse('{}', { status: 200 }));
  }
  if (mode === 'fail') { const e = new Error('cancelled'); e.name = 'AbortError'; return Promise.reject(e); }
  return Promise.resolve(new NativeResponse(JSON.stringify({ ok: true, name: 'n\u00e9e \u{1F4E6}' }),
    { status: 201, headers: { 'content-type': 'application/json' } }));
}
nativeFetch.marker = 'kept';
global.fetch = nativeFetch;
const off = process.argv[2] === 'off';
const { installArtemisHttpLogger } = require(process.argv[1]);
installArtemisHttpLogger(off ? { fetch: false } : {});
(async () => {
  const res = { same: global.fetch === nativeFetch, marker: global.fetch.marker };
  const r = await fetch('https://h.example/api/me', { method: 'post', headers: { Authorization: 'Bearer SECRETzz', 'Accept-Language': 'ar' }, body: '{"a":1}' });
  res.appBody = await r.text();
  mode = 'xhr'; await fetch('https://h.example/api/via-xhr');
  mode = 'fail'; try { await fetch('https://h.example/api/cancel'); } catch (e) { res.appError = e.name; }
  await new Promise((done) => setTimeout(done, 50));
  res.lines = out;
  process.stdout.write(JSON.stringify(res));
})();
'''


@unittest.skipUnless(NODE, 'Node.js is not installed')
class NativeFetch(unittest.TestCase):
    # Expo SDK 56+ installs a native fetch() that does not run on XMLHttpRequest.
    @staticmethod
    def run_harness(*extra):
        r = subprocess.run([NODE, '-e', FETCH_HARNESS, LOGGER, *extra], capture_output=True, text=True, encoding='utf-8', timeout=60)
        if r.returncode:
            raise AssertionError(r.stderr)
        return json.loads(r.stdout)

    @classmethod
    def setUpClass(cls):
        cls.res = cls.run_harness()
        lines = [f'12-18 10:00:00.000 I/ReactNativeJS( 7): {x}\n' for x in cls.res['lines']]
        cls.calls, _, cls.problems = rn_http.parse(lines, ['accept-language'])

    def test_native_fetch_is_logged_and_the_app_still_reads_its_body(self):
        self.assertEqual(self.problems, [])
        me = self.calls[0]
        self.assertEqual((me['method'], me['status'], me['accept_language']), ('POST', 201, 'ar'))
        self.assertIn(BOX, me['response_body'])
        self.assertEqual(json.loads(self.res['appBody'])['ok'], True)
        self.assertNotIn('SECRETzz', ''.join(self.res['lines']))
        self.assertEqual(self.res['marker'], 'kept')

    def test_fetch_over_xhr_is_not_logged_twice(self):
        self.assertFalse([c for c in self.calls if c['url'].endswith('/via-xhr')])

    def test_rejected_fetch_is_logged_as_aborted(self):
        self.assertEqual(self.res['appError'], 'AbortError')
        cancel = [c for c in self.calls if c['url'].endswith('/cancel')]
        self.assertEqual([(c['status'], c['error']) for c in cancel], [(0, 'aborted')])

    def test_fetch_option_off_leaves_fetch_alone(self):
        res = self.run_harness('off')
        self.assertTrue(res['same'])
        self.assertEqual(res['lines'], [])


if __name__ == '__main__':
    unittest.main()
