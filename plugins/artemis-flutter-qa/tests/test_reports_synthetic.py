"""End-to-end test of the report scripts on a synthetic, non-project run (portability).

A temporary project with a generic profile (Example / example.com) and one run folder is built:
results.json (one PASS, one FAIL with its defect), two screenshots, captures produced by the capture
adapter. render_report.py, build_final_report.py and build_postman.py run as subprocesses from the
temporary project root; names, production warning and DO NOT SEND must come from the profile.
"""
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, 'scripts')
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)
from capture import pretty_dio  # noqa: E402
from test_qa_profile import base_profile, to_toml, write  # noqa: E402
from test_capture_and_run import lines, req, res  # noqa: E402

RUN = 'qa/run-2026-01-02-uat'
NO_SEND_MSG = 'DO NOT SEND - changes item state (synthetic test).'


def png(rgb):
    """A valid 1x1 PNG of one color."""
    def chunk(t, data):
        return struct.pack('>I', len(data)) + t + data + struct.pack('>I', zlib.crc32(t + data) & 0xffffffff)
    raw = b'\x00' + bytes(rgb)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


class SyntheticRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp(prefix='fqa_reports_')
        cls.cwd = os.getcwd()
        os.chdir(cls.root)
        prof = base_profile()
        prof['capture']['keep_headers'] = ['accept-language', 'x-tenant-id']
        prof['safety']['no_send'] = [{'path': '/api/v1/Items', 'message': NO_SEND_MSG, 'evidence': 'synthetic'}]
        write('.qa/project.toml', to_toml(prof))
        from qa_profile import load_profile
        cls.prof = load_profile()
        login = 'https://uat-api.example.net:8001/api/v1/Account/Login'
        items = 'https://uat-api.example.net:8001/api/v1/Items'
        pretty_dio.run(lines(req('POST', login, [('Accept-Language', 'ar'), ('X-Tenant-Id', '7')], '{ "userName": "qa", "password": "x1234" }'),
                             res('POST', login, 200, 300, '{ "success": true, "result": { "name": "QA" } }')),
                       f'{RUN}/evidence/TC-01', cls.prof)
        pretty_dio.run(lines(req('GET', items, [('Accept-Language', 'ar')]),
                             res('GET', items, 200, 900, '{ "success": true, "result": null }')),
                       f'{RUN}/evidence/TC-02', cls.prof)
        for tc, color in (('TC-01', (0, 128, 0)), ('TC-02', (200, 0, 0))):
            with open(f'{RUN}/evidence/{tc}/screen.png', 'wb') as f:
                f.write(png(color))
        ev = lambda tc: [f'{RUN}/evidence/{tc}/screen.png', f'{RUN}/evidence/{tc}/api.log']  # noqa: E731
        results = {
            'run': {'app': 'Example', 'build': '1.0.0 (1)', 'device': 'emulator', 'environment': 'uat', 'date': '2026-01-02',
                    'tester': 'QA', 'schema_version': 2, 'account': 'Test customer', 'tenant': '7', 'build_source': 'dumpsys',
                    'run_window': '10:00-10:30', 'baseline_status': 'clean',
                    'sources': {'business_logic': ['docs/bl.md'], 'user_flow': 'docs/uf.md', 'decisions': 'docs/decisions.md'},
                    'preflight': [{'id': 'PRE-01', 'title': 'Environment', 'status': 'PASS', 'source': 'ENV-CHECK capture', 'evidence': []}],
                    'side_effects': [], 'not_done': [], 'limitations': ['Synthetic run.']},
            'requirements': [{'id': 'BL-1', 'text': 'Login succeeds.', 'source_file': 'docs/bl.md'},
                             {'id': 'BL-2', 'text': 'The item list is returned.', 'source_file': 'docs/bl.md'}],
            'scenarios': [
                {'id': 'TC-01', 'suite': 'Login', 'title': 'Login works', 'refs': ['BL-1'], 'priority': 'High', 'status': 'PASS',
                 'environment': 'uat', 'preconditions': 'Logged out.', 'steps': ['Open app', 'Log in'], 'expected': 'Home opens.',
                 'actual': 'Home opened.', 'api': [{'method': 'POST', 'path': '/api/v1/Account/Login', 'status': 200}],
                 'evidence': ev('TC-01'), 'device_executed': True},
                {'id': 'TC-02', 'suite': 'Items', 'title': 'Item list loads', 'refs': ['BL-2'], 'priority': 'High', 'status': 'FAIL',
                 'environment': 'uat', 'preconditions': 'Logged in.', 'steps': ['Open Items'], 'expected': 'Items are listed.',
                 'actual': 'Empty screen; result is null.', 'api': [{'method': 'GET', 'path': '/api/v1/Items', 'status': 200}],
                 'evidence': ev('TC-02'), 'device_executed': True, 'owner': 'Backend', 'severity': 'Major',
                 'triage_reason': 'GET /api/v1/Items -> 200 with result null (row 5).', 'defect_ids': ['DEF-1'], 'cycle_blocker': False},
            ],
            'ambiguities': [], 'proposed': [],
            'defects': [{'id': 'DEF-1', 'title': 'Item list result is null', 'suite': 'Items', 'owner': 'Backend', 'severity': 'Major',
                         'refs': ['BL-2'], 'scenarios': ['TC-02'], 'evidence': [f'{RUN}/evidence/TC-02/screen.png'], 'cycle_blocker': False}],
            'observations': [],
            'evidence_meta': {f'{RUN}/evidence/TC-01/screen.png': 'Home after login.', f'{RUN}/evidence/TC-02/screen.png': 'Empty item list.'},
        }
        write(f'{RUN}/results.json', json.dumps(results, indent=1))
        write(f'{RUN}/run_env.json', json.dumps({'environment': 'uat', 'api_hosts': ['uat-api.example.net:8001'], 'tenant_ids': ['7']}))
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        py = [sys.executable, '-I', '-B', '-X', 'utf8']
        cls.runs = {
            'render': subprocess.run(py + [os.path.join(SCRIPTS, 'render_report.py'), f'{RUN}/results.json', f'{RUN}/report'], capture_output=True, env=env),
            'final': subprocess.run(py + [os.path.join(SCRIPTS, 'build_final_report.py'), RUN], capture_output=True, env=env),
            'postman': subprocess.run(py + [os.path.join(SCRIPTS, 'build_postman.py'), RUN], capture_output=True, env=env),
        }

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls.cwd)
        shutil.rmtree(cls.root, ignore_errors=True)

    def out(self, k):
        r = self.runs[k]
        return r.returncode, r.stdout.decode('utf-8', 'replace') + r.stderr.decode('utf-8', 'replace')

    def test_render_report_validates(self):
        code, out = self.out('render')
        self.assertEqual(code, 0, out)
        self.assertIn('VALIDATION: PASSED', out)
        findings = json.loads(read(f'{RUN}/report/validation.json'))
        self.assertEqual([f for f in findings if f['level'] == 'ERROR'], [])
        for page in ('summary.html', 'Login.html', 'Items.html'):
            self.assertTrue(os.path.isfile(f'{RUN}/report/{page}'), page)

    def test_final_report_named_from_profile(self):
        code, out = self.out('final')
        self.assertEqual(code, 0, out)
        path = f'{RUN}/Example_Final_QA_Report_UAT_2026-01-02.html'
        self.assertTrue(os.path.isfile(path), out)
        self.assertTrue(json.loads(read(path + '.check.json'))['ok'])
        html = read(path)
        self.assertIn('Example — Final QA report — UAT', html)
        self.assertNotIn('x1234', html)

    def test_postman_from_profile(self):
        code, out = self.out('postman')
        self.assertEqual(code, 0, out)
        coll = json.loads(read(f'{RUN}/Postman/UAT_Failed_Requests.postman_collection.json'))
        self.assertTrue(coll['info']['name'].startswith('Example QA'))
        self.assertIn('Never point it at production (example.com)', coll['info']['description'])
        reqs = [it for f in coll['item'] for it in f['item']]
        self.assertTrue(reqs)
        items = [it for it in reqs if '/api/v1/Items' in it['request']['url']['raw']]
        self.assertTrue(items and all(NO_SEND_MSG in (it['request'].get('description') or '') for it in items))
        readme = read(f'{RUN}/Postman/README.md')
        self.assertIn('# Example QA', readme)
        self.assertIn('production (`example.com`)', readme)
        self.assertNotIn('x1234', json.dumps(coll))


if __name__ == '__main__':
    unittest.main()
