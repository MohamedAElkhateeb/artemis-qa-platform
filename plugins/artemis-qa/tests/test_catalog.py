"""Tests for catalog_lint.py on a temporary copy of Fixture B."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), 'scripts')
FIXTURE = os.path.join(HERE, 'fixtures', 'app_b')


def case(tc, title='A case', **over):
    f = {'Feature': 'Orders', 'Type': 'rule', 'Priority': 'High', 'Requirements': 'ORD-01', 'Preconditions': 'On Home.',
         'Steps': '1. Open Orders.', 'Expected Result': 'Newest order first [ORD-01].', 'Expected Sources': 'ORD-01',
         'Mutation': 'none', 'Status': 'ready'}
    f.update(over)
    rows = ''.join(f'| {k} | {v} |\n' for k, v in f.items() if v is not None)
    return f'### {tc} — {title}\n\n| Field | Value |\n|---|---|\n{rows}\n'


class Catalog(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_m11_')
        self.root = os.path.join(self.tmp, 'app_b')
        shutil.copytree(FIXTURE, self.root)
        os.makedirs(os.path.join(self.root, '.qa', 'catalog'))
        self.run_ok('index_sources.py', '--out', '.qa/index/sources.json')
        out = self.run_ok('readiness_check.py', 'hash', 'ORD-01')
        m = re.search(r'hash ([0-9a-f]{12})', out)
        with open(os.path.join(self.root, '.qa', 'approvals.md'), 'w', encoding='utf-8') as f:
            f.write('| Statement ID | Source | Scope | Approver | Date | Hash | Note |\n|---|---|---|---|---|---|---|\n'
                    f'| ORD-01 | bl | requirement | Product owner | 2026-12-10 | {m.group(1)} | |\n')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_script(self, script, *args):
        p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', os.path.join(SCRIPTS, script), *args],
                           capture_output=True, text=True, encoding='utf-8', cwd=self.root,
                           env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        return p.returncode, p.stdout, p.stderr

    def run_ok(self, *args):
        code, out, err = self.run_script(*args)
        self.assertEqual(code, 0, out + err)
        return out

    def lint(self, text):
        with open(os.path.join(self.root, '.qa', 'catalog', 'orders.md'), 'w', encoding='utf-8') as f:
            f.write('# Test cases: Orders\n\n' + text)
        return self.run_script('catalog_lint.py')

    def test_clean_catalog(self):
        code, out, err = self.lint(case('SL-TC-101') + case('SL-TC-102', Requirements='-', **{'Expected Sources': '-', 'Status': 'proposed'}))
        self.assertEqual(code, 0, out + err)
        self.assertIn('2 cases (proposed 1, ready 1, blocked 0); clean', out)

    def test_expected_from_observed_rejected(self):
        code, out, _ = self.lint(case('SL-TC-101', Type='navigation', Requirements='UF-02',
                                      **{'Expected Sources': 'UF-02', 'Status': 'blocked', 'Expected Result': 'Back keeps the position.'}))
        self.assertEqual(code, 1)
        self.assertIn('expected source UF-02 is OBSERVED', out)

    def test_observed_allowed_for_steps(self):
        code, out, err = self.lint(case('SL-TC-101', **{'Steps Sources': 'UF-01; code:lib/routes.dart:3'}))
        self.assertEqual(code, 0, out + err)

    def test_code_in_expected_rejected(self):
        code, out, _ = self.lint(case('SL-TC-101', **{'Expected Result': 'As in orders_view.dart:12.'}))
        self.assertEqual(code, 1)
        self.assertIn('the expected result cites code', out)

    def test_ready_needs_ready_sources(self):
        code, out, _ = self.lint(case('SL-TC-101', Requirements='ORD-04', **{'Expected Sources': 'ORD-04'}))
        self.assertEqual(code, 1)
        self.assertIn('status ready but ORD-04 is PARTIAL', out)
        code, out, err = self.lint(case('SL-TC-101', Requirements='ORD-04', **{'Expected Sources': 'ORD-04', 'Status': 'blocked'}))
        self.assertEqual(code, 0, out + err)

    def test_structure_errors(self):
        text = (case('SL-TC-101', **{'Expected Sources': 'ORD-02'}) + case('SL-TC-101') + case('XX-TC-1')
                + case('SL-TC-103', Requirements='ORD-77', **{'Expected Sources': 'ORD-77'})
                + case('SL-TC-104', Mutation=None, Owner='me') + case('SL-TC-105', Requirements='-', **{'Expected Sources': '-'})
                + '### SL-TC-106 — No table\n\ntext\n')
        code, out, _ = self.lint(text)
        self.assertEqual(code, 1)
        for part in ('expected source ORD-02 is not among its requirements', 'SL-TC-101: duplicate of line',
                     'XX-TC-1: ID must look like SL-TC-001', 'requirement ORD-77 is not defined in the index',
                     'mutation: required key is missing', 'owner: unknown key', 'a ready case cites no requirement',
                     'a ready case names no expected source', 'no | Field | Value | table'):
            self.assertIn(part, out)

    def test_existing_catalog_report_is_read_only(self):
        path = os.path.join(self.root, 'docs', 'qa-test-cases.md')
        with open(path, 'rb') as f:
            before = f.read()
        out_json = os.path.join(self.tmp, 'rep.json')
        code, out, err = self.run_script('catalog_lint.py', '--existing', 'existing', '--out', out_json)
        self.assertEqual(code, 0, out + err)
        with open(path, 'rb') as f:
            self.assertEqual(f.read(), before)
        with open(out_json, encoding='utf-8') as f:
            rep = json.load(f)[0]
        # The fixture catalog is one table row per case: the cases are counted and flagged, never dropped.
        self.assertEqual(rep['cases'], 3)
        self.assertEqual(rep['no_field_table'], ['SL-TC-001', 'SL-TC-002', 'SL-TC-003'])
        self.assertEqual(rep['cites_no_requirement'], [])
        self.assertIn('3 cases', out)
        self.assertEqual(self.run_script('catalog_lint.py', '--existing', 'nope')[0], 2)


if __name__ == '__main__':
    unittest.main()
