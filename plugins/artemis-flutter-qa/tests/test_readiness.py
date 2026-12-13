"""Tests for readiness_check.py (Gate 1) on a temporary copy of Fixture B.

Fixture B: BL ORD-01..05 (ORD-04 has a TBD), an observed (unapproved) User Flow UF-01..03, decisions
DEC-01 (cites ORD-02) and DEC-02, catalog SL-TC-001..003. Extra test cases, approvals, conflicts and
readiness settings are written into the copy at runtime. Nothing is written into the fixture itself.
"""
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

EXTRA_TCS = """| SL-TC-004 | Back from details keeps the list position | UF-02 |
| SL-TC-005 | Cancel from the details screen, then the list refreshes | ORD-03, UF-03 |
| SL-TC-006 | Late cancellation fee | ORD-04 |
| SL-TC-007 | Order archive | ORD-09 |
| SL-TC-008 | Orders list request | ORD-01 |
| SL-TC-009 | Smoke: the app opens | none |
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_m8_')
        self.root = os.path.join(self.tmp, 'app_b')
        shutil.copytree(FIXTURE, self.root)
        self.pkg = os.path.join(self.root, '.qa')
        self.append('docs/qa-test-cases.md', EXTRA_TCS)
        self.index()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_script(self, script, *args):
        p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', os.path.join(SCRIPTS, script), *args],
                           capture_output=True, text=True, encoding='utf-8', cwd=self.root,
                           env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        return p.returncode, p.stdout, p.stderr

    def index(self):
        code, _, err = self.run_script('index_sources.py', '--out', '.qa/index/sources.json')
        self.assertEqual(code, 0, err)

    def append(self, rel, text):
        with open(os.path.join(self.root, rel), 'a', encoding='utf-8') as f:
            f.write(text)

    def write(self, rel, text):
        with open(os.path.join(self.root, rel), 'w', encoding='utf-8') as f:
            f.write(text)

    def hashes(self, *ids):
        code, out, err = self.run_script('readiness_check.py', 'hash', *ids)
        self.assertEqual(code, 0, out + err)
        return {m.group(1): (m.group(2), m.group(3)) for m in re.finditer(r'^(\S+)\s+source (\S+) .* hash ([0-9a-f]{12})$', out, re.M)}

    def approve(self, *ids, scope='requirement', hash_override=None):
        rows = ['| Statement ID | Source | Scope | Approver | Date | Hash | Note |', '|---|---|---|---|---|---|---|']
        path = os.path.join(self.pkg, 'approvals.md')
        if os.path.isfile(path):
            with open(path, encoding='utf-8') as f:
                rows = [l for l in f.read().splitlines() if l.startswith('|')]
        for i, (src, h) in self.hashes(*ids).items():
            rows.append(f'| {i} | {src} | {scope} | Product owner | 2026-01-05 | {hash_override or h} | |')
        self.write('.qa/approvals.md', '# Approvals\n\n' + '\n'.join(rows) + '\n')

    def check(self, *args):
        code, out, err = self.run_script('readiness_check.py', 'check', *args)
        rep = None
        path = os.path.join(self.pkg, 'readiness', 'readiness.json')
        if code != 2 and os.path.isfile(path):
            with open(path, encoding='utf-8') as f:
                rep = json.load(f)
        return code, out, err, rep


class Readiness(Base):
    def test_nothing_approved_everything_blocked(self):
        code, out, _, rep = self.check()
        self.assertEqual(code, 1)
        self.assertEqual(rep['summary']['READY'], 0)
        self.assertIn('no approval record', rep['test_cases']['SL-TC-001']['reasons'][0])
        self.assertTrue(os.path.isfile(os.path.join(self.pkg, 'readiness', 'readiness-report.md')))

    def test_bl_only_case_ready_and_unrelated_never_block(self):
        self.approve('ORD-01')
        _, _, _, rep = self.check()
        tc = rep['test_cases']['SL-TC-001']
        self.assertEqual(tc['readiness'], 'READY')
        self.assertEqual(list(tc['document_types']), ['business_logic'])   # the unapproved UF and the TBD do not matter
        self.assertEqual(rep['requirements']['ORD-04']['state'], 'PARTIAL')

    def test_related_decision_is_needed(self):
        self.approve('ORD-02')
        _, _, _, rep = self.check()
        tc = rep['test_cases']['SL-TC-002']
        self.assertEqual(tc['readiness'], 'BLOCKED')
        self.assertEqual(tc['via_decisions'], {'DEC-01': ['ORD-02']})
        self.assertEqual(tc['document_types']['decisions']['detail'], 'DEC-01 OUTDATED/UNKNOWN APPROVAL (via ORD-02): no approval record')
        self.approve('DEC-01')
        self.assertEqual(self.check()[3]['test_cases']['SL-TC-002']['readiness'], 'READY')

    def test_navigation_case_with_unapproved_uf_blocked(self):
        self.approve('ORD-01', 'ORD-03')
        _, _, _, rep = self.check()
        tc = rep['test_cases']['SL-TC-004']
        self.assertEqual(tc['readiness'], 'BLOCKED')
        self.assertEqual(tc['document_types']['user_flow']['state'], 'OUTDATED/UNKNOWN APPROVAL')
        self.assertIn('observed source: steps only', rep['requirements']['UF-02']['detail'])

    def test_steps_only_approval_is_not_ready(self):
        self.approve('UF-02', scope='steps-only')
        _, _, _, rep = self.check()
        self.assertEqual(rep['test_cases']['SL-TC-004']['readiness'], 'BLOCKED')
        self.assertIn('approved for steps only', rep['requirements']['UF-02']['detail'])

    def test_workflow_case_needs_both(self):
        self.approve('ORD-03')
        _, _, _, rep = self.check()
        tc = rep['test_cases']['SL-TC-005']
        self.assertEqual(sorted(tc['document_types']), ['business_logic', 'user_flow'])
        self.assertEqual((tc['document_types']['business_logic']['state'], tc['readiness']), ('READY', 'BLOCKED'))
        self.approve('UF-03')
        self.assertEqual(self.check()[3]['test_cases']['SL-TC-005']['readiness'], 'READY')

    def test_conflict_until_an_approved_decision_resolves_it(self):
        self.approve('ORD-03', 'UF-03')
        cf = ('# Conflicts\n\n| CF-ID | Requirement IDs | Claims | Status | Resolved by |\n|---|---|---|---|---|\n'
              '| CF-01 | ORD-03, UF-03 | ORD-03 cancels from details; UF-03 only from the list | {status} | {by} |\n')
        self.write('.qa/conflicts.md', cf.format(status='open', by=''))
        _, _, _, rep = self.check()
        for tc in ('SL-TC-003', 'SL-TC-005'):
            self.assertEqual(rep['test_cases'][tc]['readiness'], 'BLOCKED')
        self.assertEqual(rep['requirements']['ORD-03'], {'source': 'bl', 'kind': 'business_logic', 'state': 'CONFLICTING',
                                                         'detail': 'CF-01 is open', 'blocks': ['SL-TC-003', 'SL-TC-005']})
        q = next(q for q in rep['questions'] if q['item'] == 'ORD-03')
        self.assertEqual((q['needed_by'], q['question']),
                         (['SL-TC-003', 'SL-TC-005'], 'ORD-03 is in a conflict (CF-01 is open): which approved product decision settles it?'))
        # resolved by a decision that does not exist -> input problem
        self.write('.qa/conflicts.md', cf.format(status='resolved', by='DEC-03'))
        self.assertEqual(self.check()[0], 2)
        # a real decision, not yet approved -> still CONFLICTING
        self.append('docs/decisions.md', '| DEC-03 | ORD-03 vs UF-03: cancel from the details screen and from the list. |\n')
        self.index()
        self.approve('ORD-03', 'UF-03')          # re-approve: the decisions file changed, not these statements
        _, _, _, rep = self.check()
        self.assertEqual(rep['requirements']['ORD-03']['detail'], 'CF-01 resolution DEC-03 is not READY')
        self.approve('DEC-03')
        _, _, _, rep = self.check()
        self.assertEqual(rep['test_cases']['SL-TC-005']['readiness'], 'READY')
        self.assertEqual(rep['test_cases']['SL-TC-005']['via_decisions'], {'DEC-03': ['ORD-03', 'UF-03']})

    def test_partial_even_when_approved(self):
        self.approve('ORD-04')
        _, _, _, rep = self.check()
        self.assertEqual(rep['requirements']['ORD-04']['state'], 'PARTIAL')
        self.assertIn('"TBD"', rep['requirements']['ORD-04']['detail'])

    def test_outdated_after_edit(self):
        self.approve('ORD-01', 'ORD-02')
        path = os.path.join(self.root, 'docs', 'business-logic.md')
        with open(path, encoding='utf-8') as f:
            text = f.read()
        self.write('docs/business-logic.md', text.replace('total including VAT', 'total excluding VAT'))
        code, _, err, _ = self.check()
        self.assertEqual(code, 2)                              # stale index: never evaluated against old hashes
        self.assertIn('changed after the index was built', err)
        self.index()
        _, _, _, rep = self.check()
        self.assertTrue(rep['requirements']['ORD-02']['detail'].startswith('outdated: approved hash'))
        self.assertEqual(rep['requirements']['ORD-01']['state'], 'READY')

    def test_missing_definition_and_no_citation(self):
        _, _, _, rep = self.check()
        self.assertEqual(rep['requirements']['ORD-09']['state'], 'MISSING')
        self.assertIn('cites no requirement ID', rep['test_cases']['SL-TC-009']['reasons'][0])
        qs = [q['question'] for q in rep['questions']]
        self.assertIn('ORD-09 is cited but defined nowhere: which document defines it?', qs)

    def test_needs_and_not_applicable(self):
        self.approve('ORD-01', 'ORD-03')
        self.write('.qa/readiness.toml', 'schema_version = 1\n[needs]\n"SL-TC-003" = ["user_flow"]\n"SL-TC-008" = ["api"]\n')
        _, _, _, rep = self.check()
        self.assertEqual(rep['test_cases']['SL-TC-003']['document_types']['user_flow'],
                         {'state': 'MISSING', 'detail': 'needs a user_flow statement but cites none', 'ids': []})
        self.assertEqual(rep['test_cases']['SL-TC-008']['document_types']['api']['detail'], 'no api source is registered')
        self.append('.qa/readiness.toml', '[[not_applicable]]\ntest_case = "SL-TC-008"\nkind = "api"\n'
                    'reason = "The list content is checked on screen; no contract field is asserted."\n')
        _, _, _, rep = self.check()
        self.assertEqual(rep['test_cases']['SL-TC-008']['readiness'], 'READY')
        self.assertEqual(rep['test_cases']['SL-TC-008']['document_types']['api']['state'], 'NOT APPLICABLE')

    def test_all_six_states_in_one_run(self):
        self.approve('ORD-01', 'ORD-04')
        self.write('.qa/conflicts.md', '| CF-ID | Requirement IDs | Claims | Status | Resolved by |\n|---|---|---|---|---|\n'
                                       '| CF-01 | ORD-03, UF-03 | x | open | |\n')
        self.write('.qa/readiness.toml', 'schema_version = 1\n[[not_applicable]]\ntest_case = "SL-TC-001"\nkind = "api"\n'
                                         'reason = "No contract field is asserted."\n')
        _, _, _, rep = self.check()
        seen = {v['state'] for r in rep['test_cases'].values() for v in r['document_types'].values()}
        self.assertEqual(seen, {'READY', 'PARTIAL', 'MISSING', 'CONFLICTING', 'OUTDATED/UNKNOWN APPROVAL', 'NOT APPLICABLE'})

    def test_questions_ordered_by_unblocked_count(self):
        _, _, _, rep = self.check()
        counts = [len(q['needed_by']) for q in rep['questions']]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertEqual([(q['item'], q['needed_by'], q['unblocks_alone']) for q in rep['questions'][:2]],
                         [('ORD-01', ['SL-TC-001', 'SL-TC-008'], ['SL-TC-001', 'SL-TC-008']),
                          ('ORD-03', ['SL-TC-003', 'SL-TC-005'], ['SL-TC-003'])])     # SL-TC-005 also waits for UF-03

    def test_scope_selection(self):
        code, _, _, rep = self.check('--tc', 'SL-TC-001', '--tc', 'SL-TC-004')
        self.assertEqual(sorted(rep['test_cases']), ['SL-TC-001', 'SL-TC-004'])
        self.assertEqual(rep['scope']['catalogs'], ['existing'])
        self.assertEqual(self.check('--catalog', 'nope')[0], 2)
        self.assertEqual(self.check('--tc', 'SL-TC-404')[0], 2)

    def test_deterministic(self):
        self.approve('ORD-01')
        self.check()
        with open(os.path.join(self.pkg, 'readiness', 'readiness.json'), 'rb') as f:
            first = f.read()
        self.check()
        with open(os.path.join(self.pkg, 'readiness', 'readiness.json'), 'rb') as f:
            self.assertEqual(f.read(), first)


class RejectedInputs(Base):
    def assert_rejected(self, text_in_err):
        code, _, err, _ = self.check()
        self.assertEqual(code, 2)
        self.assertIn(text_in_err, err)
        self.assertFalse(os.path.isdir(os.path.join(self.pkg, 'readiness')))   # nothing written

    def test_general_approval_rejected(self):
        for cell in ('all', 'ORD-01..ORD-03', 'ORD-01, ORD-02', '*'):
            self.write('.qa/approvals.md', '| Statement ID | Source | Scope | Approver | Date | Hash | Note |\n|---|---|---|---|---|---|---|\n'
                                           f'| {cell} | bl | requirement | PO | 2026-01-05 | aaaaaaaaaaaa | |\n')
            self.assert_rejected('one ID per row')

    def test_bad_approval_fields(self):
        h = self.hashes('ORD-01')['ORD-01'][1]
        self.write('.qa/approvals.md', '| Statement ID | Source | Scope | Approver | Date | Hash | Note |\n|---|---|---|---|---|---|---|\n'
                                       f'| ORD-01 | uf | everything |  | 5/1/2026 | {h[:6]} | |\n')
        code, _, err, _ = self.check()
        self.assertEqual(code, 2)
        for part in ('does not define ORD-01', 'scope', 'approver is empty', 'YYYY-MM-DD', '12-character'):
            self.assertIn(part, err)

    def test_not_applicable_needs_reason_and_cannot_cover_cited_type(self):
        self.write('.qa/readiness.toml', 'schema_version = 1\n[[not_applicable]]\ntest_case = "SL-TC-001"\nkind = "api"\nreason = "  "\n')
        self.assert_rejected('needs a written reason')
        self.write('.qa/readiness.toml', 'schema_version = 1\n[[not_applicable]]\ntest_case = "SL-TC-001"\n'
                                         'kind = "business_logic"\nreason = "x"\n')
        self.assert_rejected('cannot be NOT APPLICABLE')

    def test_unknown_settings_key(self):
        self.write('.qa/readiness.toml', 'schema_version = 1\napproved = ["ORD-01"]\n')
        self.assert_rejected('unknown key')

    def test_index_must_match_profile(self):
        os.remove(os.path.join(self.pkg, 'index', 'sources.json'))
        self.assert_rejected('no source index')


if __name__ == '__main__':
    unittest.main()
