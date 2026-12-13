"""Tests for trace_index.py (traceability, coverage, review, scope) on a temporary copy of Fixture B.
A second catalog ("cart", SL-TC-2xx) is added at runtime to test scope selection."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), 'scripts')
FIXTURE = os.path.join(HERE, 'fixtures', 'app_b')
CART = ("  { id = \"cart\", feature = \"Payment\", path = \"docs/qa-cart-cases.md\", "
        "tc_id_pattern = '\\bSL-TC-2\\d{2}\\b', read_only = true },\n")
COV_HEAD = '| Requirement ID | Decision | Reason | Decided by | Date |\n|---|---|---|---|---|\n'


class Trace(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_m12_')
        self.root = os.path.join(self.tmp, 'app_b')
        shutil.copytree(FIXTURE, self.root)
        self.edit('.qa/project.toml', lambda t: t.replace('catalogs = [\n', 'catalogs = [\n' + CART, 1)
                  .replace("tc_id_pattern = '\\bSL-TC-\\d{3}\\b'", "tc_id_pattern = '\\bSL-TC-0\\d{2}\\b'"))
        self.write('docs/qa-cart-cases.md', '# Cart cases\n\n| ID | Title | Refs |\n|---|---|---|\n'
                   '| SL-TC-201 | Payment methods come from the backend | ORD-05 |\n| SL-TC-202 | Smoke | none |\n')
        self.index()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, text):
        with open(os.path.join(self.root, rel), 'w', encoding='utf-8') as f:
            f.write(text)

    def edit(self, rel, fn):
        with open(os.path.join(self.root, rel), encoding='utf-8') as f:
            text = f.read()
        new = fn(text)
        self.assertNotEqual(new, text)
        self.write(rel, new)

    def run_script(self, script, *args):
        p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', os.path.join(SCRIPTS, script), *args],
                           capture_output=True, text=True, encoding='utf-8', cwd=self.root,
                           env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        return p.returncode, p.stdout, p.stderr

    def index(self):
        code, out, err = self.run_script('index_sources.py', '--out', '.qa/index/sources.json')
        self.assertEqual(code, 0, out + err)

    def trace(self, *args):
        code, out, err = self.run_script('trace_index.py', *args)
        rep = None
        if code != 2:
            with open(os.path.join(self.root, '.qa', 'review', 'trace.json'), encoding='utf-8') as f:
                rep = json.load(f)
        return code, out, err, rep

    def test_default_scope_both_catalogs(self):
        code, out, _, rep = self.trace()
        self.assertEqual(code, 1)
        self.assertEqual(rep['scope'], {'catalogs': ['cart', 'existing'], 'requirements_from': ['bl', 'uf']})
        self.assertEqual(rep['coverage']['ORD-01'], {'state': 'COVERED', 'test_cases': ['SL-TC-001']})
        self.assertEqual(rep['coverage']['ORD-05']['test_cases'], ['SL-TC-201'])
        gaps = sorted(r for r, v in rep['coverage'].items() if v['state'] == 'GAP')
        self.assertEqual(gaps, ['ORD-04', 'UF-01', 'UF-02', 'UF-03'])
        self.assertEqual(rep['review']['SL-TC-202'], {'catalog': 'cart', 'class': 'UNTRACEABLE', 'reason': 'cites no requirement ID',
                                                      'requirements': [], 'readiness': 'BLOCKED'})
        self.assertNotIn('DEC-01', rep['coverage'])          # decisions are not coverage targets

    def test_scope_selection(self):
        _, _, _, rep = self.trace('--catalog', 'existing')
        self.assertEqual(sorted(rep['review']), ['SL-TC-001', 'SL-TC-002', 'SL-TC-003'])
        self.assertEqual(rep['coverage']['ORD-05']['state'], 'GAP')
        _, _, _, rep = self.trace('--catalog', 'cart', '--requirements-from', 'bl')
        self.assertEqual(sorted(rep['review']), ['SL-TC-201', 'SL-TC-202'])
        self.assertEqual(sorted(rep['coverage']), ['ORD-01', 'ORD-02', 'ORD-03', 'ORD-04', 'ORD-05'])
        self.assertEqual(self.trace('--catalog', 'nope')[0], 2)
        self.assertEqual(self.trace('--requirements-from', 'nope')[0], 2)

    def test_coverage_decisions_need_a_reason(self):
        rows = ''.join(f'| {r} | out-of-scope | Not in this release. | Product owner | 2026-12-10 |\n'
                       for r in ('ORD-04', 'UF-01', 'UF-02', 'UF-03'))
        self.write('.qa/coverage.md', COV_HEAD + rows)
        code, out, _, rep = self.trace('--catalog', 'existing', '--catalog', 'cart')
        self.assertEqual(code, 1)                             # SL-TC-202 is still untraceable, but no gap is left
        self.assertEqual(rep['summary']['GAP'], 0)
        self.assertEqual(rep['coverage']['ORD-04']['state'], 'EXPLAINED')
        self.write('.qa/coverage.md', COV_HEAD + '| ORD-04 | out-of-scope |  | Product owner | 2026-12-10 |\n')
        code, _, err, _ = self.trace()
        self.assertEqual(code, 2)
        self.assertIn('the reason is mandatory', err)
        self.write('.qa/coverage.md', COV_HEAD + '| ORD-04 | skip | x |  | 2026-12-10 |\n')
        code, _, err, _ = self.trace()
        self.assertIn('decision must be one of', err)
        self.assertIn('"Decided by" is mandatory', err)

    def test_broken_reference(self):
        self.edit('docs/qa-cart-cases.md', lambda t: t + '| SL-TC-203 | Archive | ORD-09 |\n')
        self.index()
        code, _, _, rep = self.trace()
        self.assertEqual(code, 1)
        self.assertEqual(rep['review']['SL-TC-203']['class'], 'BROKEN REFERENCE')
        self.assertEqual(rep['review']['SL-TC-203']['reason'], 'cites ORD-09, defined nowhere')

    def test_clean_scope_exits_zero(self):
        self.write('.qa/coverage.md', COV_HEAD + '| ORD-04 | not-covered | Fee amount is TBD. | Product owner | 2026-12-10 |\n')
        code, out, err, rep = self.trace('--catalog', 'existing', '--requirements-from', 'bl')
        self.assertEqual(code, 1, out + err)                  # ORD-05 is only covered by the cart catalog
        code, out, err, rep = self.trace('--requirements-from', 'bl')
        self.assertEqual(code, 1)                             # SL-TC-202 cites nothing
        self.edit('docs/qa-cart-cases.md', lambda t: t.replace('| SL-TC-202 | Smoke | none |', '| SL-TC-202 | Smoke | ORD-01 |'))
        self.index()
        code, out, err, rep = self.trace('--requirements-from', 'bl')
        self.assertEqual(code, 0, out + err)
        self.assertIn('covered 4, explained 1, gap 0', out)


if __name__ == '__main__':
    unittest.main()
