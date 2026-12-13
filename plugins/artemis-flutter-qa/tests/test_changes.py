"""Tests for changes.py (manifest and change detection) on a temporary copy of Fixture B."""
import copy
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
sys.path.insert(0, SCRIPTS)
import changes  # noqa: E402

EXTRA = '| SL-TC-005 | Cancel from details | ORD-03, UF-03 |\n| SL-TC-006 | Late cancellation fee | ORD-04 |\n'


class Changes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_m10_')
        self.root = os.path.join(self.tmp, 'app_b')
        shutil.copytree(FIXTURE, self.root)
        self.edit('docs/qa-test-cases.md', lambda t: t + EXTRA)
        self.index()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_script(self, script, *args):
        p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', os.path.join(SCRIPTS, script), *args],
                           capture_output=True, text=True, encoding='utf-8', cwd=self.root,
                           env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        return p.returncode, p.stdout, p.stderr

    def index(self):
        code, out, err = self.run_script('index_sources.py', '--out', '.qa/index/sources.json')
        self.assertEqual(code, 0, out + err)

    def edit(self, rel, fn):
        path = os.path.join(self.root, rel)
        with open(path, encoding='utf-8') as f:
            text = f.read()
        with open(path, 'w', encoding='utf-8') as f:
            f.write(fn(text))

    def diff(self):
        code, out, err = self.run_script('changes.py', 'diff', '--out', os.path.join(self.tmp, 'diff.json'))
        res = None
        if code != 2:
            with open(os.path.join(self.tmp, 'diff.json'), encoding='utf-8') as f:
                res = json.load(f)
        return code, out, err, res

    def snapshot(self):
        code, out, err = self.run_script('changes.py', 'snapshot')
        self.assertEqual(code, 0, out + err)

    def test_first_run_is_full(self):
        code, out, _, res = self.diff()
        self.assertEqual(code, 1)
        self.assertIn('FULL re-analysis: no manifest', out)

    def test_no_changes(self):
        self.snapshot()
        code, out, _, res = self.diff()
        self.assertEqual((code, out.strip()), (0, 'no changes since the last analysis'))

    def test_requirement_edit_affects_only_its_test_cases(self):
        self.snapshot()
        self.edit('docs/business-logic.md', lambda t: t.replace('The fee amount is TBD.', 'The fee is 10.'))
        self.index()
        code, out, _, res = self.diff()
        self.assertEqual(code, 1)
        self.assertEqual(res['changed']['requirements'], {'added': [], 'removed': [], 'changed': ['ORD-04']})
        self.assertEqual(res['affected_test_cases'], {'SL-TC-006': ['cites ORD-04']})
        self.assertEqual(res['changed']['files'], ['docs/business-logic.md'])
        self.assertIn('re-analyze SL-TC-006: cites ORD-04', out)

    def test_decision_edit_affects_test_cases_of_the_requirement_it_cites(self):
        self.snapshot()
        self.edit('docs/decisions.md', lambda t: t.replace('Confirmed.', 'Confirmed by Finance.'))
        self.index()
        _, _, _, res = self.diff()
        self.assertEqual(res['changed']['requirements']['changed'], ['DEC-01'])
        self.assertEqual(res['affected_test_cases'], {'SL-TC-002': ['cites ORD-02']})

    def test_test_case_edit(self):
        self.snapshot()
        self.edit('docs/qa-test-cases.md', lambda t: t.replace('Orders list loads', 'Orders list loads with 20 rows'))
        self.index()
        _, _, _, res = self.diff()
        self.assertEqual(res['changed']['test_cases']['changed'], ['SL-TC-001'])
        self.assertEqual(res['affected_test_cases'], {'SL-TC-001': ['own text changed']})

    def test_removed_requirement(self):
        self.snapshot()
        self.edit('docs/business-logic.md', lambda t: t.replace('- **ORD-05** ', '- '))
        self.index()
        _, _, _, res = self.diff()
        self.assertEqual(res['changed']['requirements']['removed'], ['ORD-05'])
        self.assertEqual(res['affected_test_cases'], {})        # nothing cites ORD-05

    def test_stale_index_is_input_problem(self):
        self.snapshot()
        self.edit('docs/user-flow.md', lambda t: t + '\nMore text.\n')
        code, _, err, _ = self.diff()
        self.assertEqual(code, 2)
        self.assertIn('changed after the index was built', err)

    def test_core_version_change_forces_full(self):
        with open(os.path.join(self.root, '.qa', 'index', 'sources.json'), encoding='utf-8') as f:
            idx = json.load(f)
        base = changes.snapshot(idx)
        for mutate, text in ((lambda m: m['versions']['rules'].update({'triage.md': '0'}), 'rules triage.md'),
                             (lambda m: m['versions']['templates'].update({'draft.md': 'x'}), 'templates draft.md'),
                             (lambda m: m['versions'].update(analyzer_version='0'), 'analyzer_version')):
            m = copy.deepcopy(base)
            mutate(m)
            res = changes.diff(m, idx)
            self.assertTrue(any(text in f for f in res['full']), res['full'])
        self.assertEqual(changes.diff(base, idx)['full'], [])

    def test_fixture_conflict_stays_open(self):
        """UF-03 (cancel only from the list) vs ORD-03 (cancel from details): a CF, never resolved by the analysis."""
        with open(os.path.join(self.root, '.qa', 'conflicts.md'), 'w', encoding='utf-8') as f:
            f.write('| CF-ID | Requirement IDs | Claims | Status | Resolved by |\n|---|---|---|---|---|\n'
                    '| CF-01 | ORD-03, UF-03 | ORD-03: cancel from details; UF-03: only from the list | open | |\n')
        self.snapshot()
        self.edit('docs/user-flow.md', lambda t: t.replace('the list refreshes.', 'the list refreshes at once.'))
        self.index()
        _, _, _, res = self.diff()
        self.assertEqual(res['affected_test_cases'], {'SL-TC-005': ['cites UF-03']})
        code, out, err = self.run_script('readiness_check.py', 'check', '--tc', 'SL-TC-005')
        self.assertEqual(code, 1, out + err)
        with open(os.path.join(self.root, '.qa', 'readiness', 'readiness.json'), encoding='utf-8') as f:
            rep = json.load(f)
        self.assertEqual(rep['requirements']['UF-03']['state'], 'CONFLICTING')
        with open(os.path.join(self.root, '.qa', 'conflicts.md'), encoding='utf-8') as f:
            self.assertIn('| open |', f.read())


if __name__ == '__main__':
    unittest.main()
