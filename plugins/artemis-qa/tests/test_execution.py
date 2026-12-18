"""Tests for append_result.py and api_query.py. Generic data only; no device."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), 'scripts')
PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 16


def run(script, *args, stdin=None):
    p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', os.path.join(SCRIPTS, script), *args],
                       capture_output=True, text=True, encoding='utf-8', input=stdin,
                       env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    return p.returncode, p.stdout, p.stderr


def scenario(**over):
    s = {'id': 'EX-TC-001', 'suite': 'Orders', 'title': 'Orders list loads', 'status': 'PASS', 'device_executed': True,
         'refs': ['ORD-01'], 'preconditions': 'Logged in.', 'steps': ['Open Orders'], 'expected': 'Newest first.',
         'actual': 'Newest first.', 'evidence': ['evidence/EX-TC-001/list.png']}
    s.update(over)
    return s


class AppendResult(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_m13_')
        self.qa = os.path.join(self.tmp, 'run-2026-12-10-uat')
        os.makedirs(self.qa)
        with open(os.path.join(self.qa, 'run_env.json'), 'w', encoding='utf-8') as f:
            json.dump({'environment': 'uat'}, f)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def add(self, kind, entry, *extra):
        return run('append_result.py', self.qa, kind, '--json', '-', *extra, stdin=json.dumps(entry))

    def results(self):
        with open(os.path.join(self.qa, 'results.json'), encoding='utf-8') as f:
            return json.load(f)

    def test_append_and_no_temp_left(self):
        code, out, err = self.add('scenario', scenario())
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.results()['scenarios'][0]['id'], 'EX-TC-001')
        self.assertEqual(self.results()['run']['schema_version'], 2)
        self.assertEqual(sorted(os.listdir(self.qa)), ['results.json', 'run_env.json'])

    def test_duplicate_needs_replace_and_reason(self):
        self.add('scenario', scenario())
        self.assertEqual(self.add('scenario', scenario(status='BLOCKED', reason='x'))[0], 1)
        self.assertEqual(self.add('scenario', scenario(status='BLOCKED', reason='x'), '--replace')[0], 1)
        code, out, err = self.add('scenario', scenario(status='BLOCKED', reason='server down', device_executed=True),
                                  '--replace', '--reason', 'retest on a new build')
        self.assertEqual(code, 0, out + err)
        data = self.results()
        self.assertEqual(len(data['scenarios']), 1)
        self.assertEqual((data['scenarios'][0]['status'], data['scenarios'][0]['original_status']), ('BLOCKED', 'PASS'))
        fields = {c['field'] for c in data['revision_log']['changes']}
        self.assertEqual(fields, {'status', 'reason'})
        self.assertTrue(all(c['reason'] == 'retest on a new build' for c in data['revision_log']['changes']))

    def test_fail_needs_its_record_fields(self):
        code, out, _ = self.add('scenario', scenario(status='FAIL', evidence=[], refs=[]))
        self.assertEqual(code, 1)
        for part in ('FAIL record missing', 'screenshot', 'API or code evidence', 'owner', 'severity', 'rule/decision reference'):
            self.assertIn(part, out)
        self.assertFalse(os.path.exists(os.path.join(self.qa, 'results.json')))   # nothing written
        good = scenario(status='FAIL', owner='Backend', severity='Major', actual='Server error.',
                        api=[{'method': 'GET', 'path': '/api/v1/Orders/List', 'status': 500, 'ms': 300}])
        self.assertEqual(self.add('scenario', good)[0], 0)

    def test_rules_and_secrets(self):
        cases = [
            (scenario(status='PASSED'), "'PASSED' is not one of"),
            (scenario(device_executed=False), 'PASS without device execution'),
            (scenario(status='NOT RUN', reason='waiting'), 'NOT RUN but device_executed is true'),
            (scenario(actual='Header Authorization: Bearer abcdefghijklmnop123'), 'looks like a secret'),
            (scenario(api=[{'method': 'FETCH', 'path': '/x'}]), "'FETCH' is not one of"),
            ({'id': 'EX-TC-002', 'status': 'PASS'}, 'suite: required key is missing'),
        ]
        for entry, text in cases:
            code, out, _ = self.add('scenario', entry)
            self.assertEqual(code, 1, entry)
            self.assertIn(text, out)

    def test_phone_and_name_allowed_in_evidence(self):
        code, out, err = self.add('scenario', scenario(actual='Account Sara, phone +966 55 123 4567, shows 3 orders.'))
        self.assertEqual(code, 0, out + err)

    def test_other_kinds(self):
        self.assertEqual(self.add('preflight', {'id': 'PRE-01', 'title': 'Build', 'status': 'PASS', 'source': 'dumpsys'})[0], 0)
        self.assertEqual(self.add('side_effect', {'type': 'create', 'item': 'Order 42', 'scenario': 'EX-TC-003'})[0], 0)
        self.assertEqual(self.add('defect', {'id': 'DEF-01', 'title': 'x', 'owner': 'Backend', 'severity': 'Major',
                                             'scenarios': ['EX-TC-001']})[0], 0)
        self.assertEqual(self.add('defect', {'id': 'DEF-02', 'title': 'x', 'owner': 'Unknown', 'severity': 'Major',
                                             'scenarios': []})[0], 1)
        data = self.results()
        self.assertEqual(data['run']['preflight'][0]['id'], 'PRE-01')
        self.assertEqual(data['run']['side_effects'][0]['item'], 'Order 42')
        code, out, _ = run('append_result.py', self.qa, 'check')
        self.assertEqual(code, 0, out)

    def test_render_report_accepts_the_file(self):
        os.makedirs(os.path.join(self.qa, 'evidence', 'EX-TC-001'))
        with open(os.path.join(self.qa, 'evidence', 'EX-TC-001', 'list.png'), 'wb') as f:
            f.write(PNG)
        self.add('scenario', scenario(evidence=[os.path.join(self.qa, 'evidence', 'EX-TC-001', 'list.png').replace('\\', '/')]))
        code, out, err = run('render_report.py', os.path.join(self.qa, 'results.json'), os.path.join(self.qa, 'report'))
        self.assertEqual(code, 0, out + err)

    def test_not_a_run_folder(self):
        os.remove(os.path.join(self.qa, 'run_env.json'))
        self.assertEqual(self.add('scenario', scenario())[0], 2)


class ApiQuery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_m13q_')
        calls = [{'method': 'GET', 'url': 'https://uat-api.example/api/v1/Orders/List', 'host': 'uat-api.example',
                  'path': '/api/v1/Orders/List', 'status': 200, 'ms': 300, 'headers': {'accept-language': 'ar'},
                  'request_body': None, 'response_body': '{"success": true, "result": [' + '1,' * 3000 + '1]}'},
                 {'method': 'POST', 'url': 'https://uat-api.example/api/v1/Orders/Cancel', 'host': 'uat-api.example',
                  'path': '/api/v1/Orders/Cancel', 'status': 200, 'ms': 6200, 'headers': {},
                  'request_body': '{"id": 7}', 'response_body': '{"success":false,"message":"Not allowed"}'},
                 {'method': 'GET', 'url': 'https://uat-api.example/api/v1/Orders/Details', 'host': 'uat-api.example',
                  'path': '/api/v1/Orders/Details', 'status': 500, 'ms': 120, 'headers': {}, 'request_body': None,
                  'response_body': 'error'}]
        with open(os.path.join(self.tmp, 'api.json'), 'w', encoding='utf-8') as f:
            json.dump({'calls': calls, 'flutter_errors': []}, f)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_filters(self):
        code, out, _ = run('api_query.py', self.tmp)
        self.assertEqual(code, 0)
        self.assertIn('3 of 3 call(s) match', out)
        code, out, _ = run('api_query.py', self.tmp, '--failed')
        self.assertIn('#2 POST 200 6200 ms', out)
        self.assertIn('#3 GET 500', out)
        self.assertIn('2 of 3', out)
        self.assertIn('1 of 3', run('api_query.py', self.tmp, '--slow', '5000')[1])
        self.assertIn('1 of 3', run('api_query.py', self.tmp, '--path', 'cancel', '--method', 'post')[1])
        self.assertEqual(run('api_query.py', self.tmp, '--status', '404')[0], 1)

    def test_show_cuts_long_bodies(self):
        code, out, _ = run('api_query.py', os.path.join(self.tmp, 'api.json'), '--show', '1', '--max-body', '100')
        self.assertEqual(code, 0)
        self.assertIn('URL: https://uat-api.example/api/v1/Orders/List', out)
        self.assertIn('accept-language: ar', out)
        self.assertIn('[cut:', out)
        self.assertEqual(run('api_query.py', self.tmp, '--show', '9')[0], 1)
        self.assertEqual(run('api_query.py', os.path.join(self.tmp, 'nope.json'))[0], 2)


if __name__ == '__main__':
    unittest.main()
