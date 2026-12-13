"""Tests for build_perf_report.py, and that the QA report scripts never read perf/. Generic data; no device."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, 'scripts')
FIXTURE = os.path.join(HERE, 'fixtures', 'app_b')
sys.path.insert(0, SCRIPTS)
import build_perf_report as bp  # noqa: E402
import qa_profile  # noqa: E402

PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 16


def run(script, *args, cwd=None):
    p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', os.path.join(SCRIPTS, script), *args],
                       capture_output=True, text=True, encoding='utf-8', cwd=cwd,
                       env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    return p.returncode, p.stdout, p.stderr


def call(path, ms, method='GET', status=200):
    c = {'method': method, 'url': f'https://uat-api.shoplite.example{path}', 'host': 'uat-api.shoplite.example', 'path': path,
         'status': status, 'headers': {}, 'request_body': None, 'response_body': '{"success": true}'}
    if ms is not None:
        c['ms'] = ms
    return c


class Classify(unittest.TestCase):
    def test_boundaries(self):
        for ms, cls in ((0, 'FAST'), (2000, 'FAST'), (2001, 'MEDIUM'), (5000, 'MEDIUM'), (5001, 'SLOW'),
                        (None, 'NOT MEASURED'), (-1, 'NOT MEASURED'), (True, 'NOT MEASURED'), ('900', 'NOT MEASURED')):
            self.assertEqual(bp.classify(ms), cls, ms)


class PerfReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_m14_')
        self.root = os.path.join(self.tmp, 'app_b')
        shutil.copytree(FIXTURE, self.root)
        self.qa = os.path.join(self.root, 'qa', 'run-2026-12-10-uat')
        for tc, calls in (('SL-TC-001', [call('/api/v1/Orders/List', 300), call('/api/v1/Orders/List?page=2', 2500)]),
                          ('SL-TC-003', [call('/api/v1/Orders/Cancel', 6100, 'POST'), call('/api/v1/Orders/Details', None)])):
            os.makedirs(os.path.join(self.qa, 'evidence', tc))
            with open(os.path.join(self.qa, 'evidence', tc, 'api.json'), 'w', encoding='utf-8') as f:
                json.dump({'calls': calls, 'flutter_errors': []}, f)
        with open(os.path.join(self.qa, 'run_env.json'), 'w', encoding='utf-8') as f:
            json.dump({'environment': 'uat'}, f)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def perf(self, *extra):
        return run('build_perf_report.py', self.qa, *extra, cwd=self.root)

    def test_report(self):
        code, out, err = self.perf('--authorized-by', 'QA lead')
        self.assertEqual(code, 0, out + err)
        self.assertIn('4 calls, 3 endpoints: FAST 1, MEDIUM 1, SLOW 1, NOT MEASURED 1', out)
        with open(os.path.join(self.qa, 'perf', 'perf.json'), encoding='utf-8') as f:
            rep = json.load(f)
        with open(os.path.join(SKILL, 'schemas', 'perf.schema.json'), encoding='utf-8') as f:
            problems = []
            qa_profile._validate(rep, json.load(f), '', problems)
        self.assertEqual(problems, [])
        lst = next(e for e in rep['endpoints'] if e['path'] == '/api/v1/Orders/List')
        self.assertEqual((lst['calls'], lst['min_ms'], lst['max_ms'], lst['class_of_max']), (2, 300, 2500, 'MEDIUM'))
        det = next(e for e in rep['endpoints'] if e['path'] == '/api/v1/Orders/Details')
        self.assertEqual((det['measured'], det['class_of_max']), (0, 'NOT MEASURED'))
        self.assertEqual([x['item'] for x in rep['not_measured']], ['Navigation time between screens', 'Screen load / render time'])
        with open(os.path.join(self.qa, 'perf', 'perf-report.html'), encoding='utf-8') as f:
            page = f.read()
        self.assertIn('Authorized by QA lead', page)
        self.assertNotRegex(page, r'\b(PASS|FAIL)\b')               # no QA verdicts in the perf report

    def test_deterministic(self):
        self.perf('--authorized-by', 'QA lead')
        with open(os.path.join(self.qa, 'perf', 'perf.json'), 'rb') as f:
            first = f.read()
        self.perf('--authorized-by', 'QA lead')
        with open(os.path.join(self.qa, 'perf', 'perf.json'), 'rb') as f:
            self.assertEqual(f.read(), first)

    def test_needs_authorization_and_a_run_folder(self):
        self.assertEqual(self.perf()[0], 2)                             # argparse: --authorized-by is required
        self.assertEqual(self.perf('--authorized-by', '  ')[0], 2)
        os.remove(os.path.join(self.qa, 'run_env.json'))
        self.assertEqual(self.perf('--authorized-by', 'QA lead')[0], 2)
        self.assertFalse(os.path.isdir(os.path.join(self.qa, 'perf')))

    def test_qa_report_ignores_perf(self):
        ev = os.path.join(self.qa, 'evidence', 'SL-TC-001', 'list.png')
        with open(ev, 'wb') as f:
            f.write(PNG)
        results = {'run': {'schema_version': 2}, 'scenarios': [{
            'id': 'SL-TC-001', 'suite': 'Orders', 'title': 'Orders list loads', 'status': 'PASS', 'device_executed': True,
            'refs': ['ORD-01'], 'preconditions': 'x', 'steps': ['x'], 'expected': 'x', 'actual': 'x',
            'evidence': [ev.replace('\\', '/'), os.path.join(self.qa, 'evidence', 'SL-TC-001', 'api.json').replace('\\', '/')]}]}
        with open(os.path.join(self.qa, 'results.json'), 'w', encoding='utf-8') as f:
            json.dump(results, f)

        def validation():
            code, out, err = run('render_report.py', os.path.join(self.qa, 'results.json'), os.path.join(self.qa, 'report'))
            with open(os.path.join(self.qa, 'report', 'validation.json'), encoding='utf-8') as f:
                return code, f.read()
        before = validation()
        self.perf('--authorized-by', 'QA lead')
        self.assertEqual(validation(), before)
        # static guard: no QA report script names the perf folder or file
        for name in ('render_report.py', 'build_final_report.py', 'build_postman.py', 'append_result.py'):
            with open(os.path.join(SCRIPTS, name), encoding='utf-8') as f:
                self.assertIsNone(re.search(r"perf[/\\.']|perf\.json|perf-report", f.read()), name)


if __name__ == '__main__':
    unittest.main()
