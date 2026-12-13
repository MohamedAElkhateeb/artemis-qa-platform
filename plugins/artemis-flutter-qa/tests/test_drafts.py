"""Tests for draft_lint.py (Gate 2) on a temporary copy of Fixture B. Drafts, questions, conflicts and
approvals are written into the copy at runtime."""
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

ROWS = {
    'SL-UF-01': ('Orders lists the newest order first.', 'CONFIRMED', 'req:ORD-01'),
    'SL-UF-02': ('The Orders route is /orders.', 'OBSERVED (code)', 'code:lib/routes.dart:3'),
    'SL-UF-03': ('Tapping an order opens its details.', 'OBSERVED (device)', 'device:run-x/SL-TC-002/step-3.png'),
    'SL-UF-04': ('Cancel sends a cancel request.', 'OBSERVED (API)', 'api:POST Orders/Cancel'),
    'SL-UF-05': ('Cancel is offered only for New orders.', 'INFERRED', 'code:lib/features/orders/data/orders_remote_data_source.dart:1; q:Q-01'),
    'SL-UF-06': ('What Back does on the confirmation dialog.', 'UNKNOWN', 'q:Q-02'),
    'SL-UF-07': ('Where cancellation starts.', 'CONFLICT', 'cf:CF-01'),
    'SL-UF-08': ('Whether a cancelled order stays in the list.', 'NEEDS PRODUCT DECISION', 'q:Q-03'),
}
DRAFT_SOURCE = ("  { id = \"draft-orders-uf\", kind = \"user_flow\", path = \".qa/drafts/orders-user-flow.md\", "
                "id_patterns = ['\\bSL-UF-\\d{2}\\b'], status_hint = \"unknown\" },\n")


def draft_text(rows=None, status='draft', feature='Orders', kind='user_flow'):
    rows = ROWS if rows is None else rows
    out = ['# Draft: Orders - User Flow', '', f'feature: {feature}', f'kind: {kind}', f'status: {status}', '',
           '| Statement ID | Statement | Class | Sources | Note |', '|---|---|---|---|---|']
    out += [f'| {i} | {s} | {c} | {src} | |' for i, (s, c, src) in rows.items()]
    return '\n'.join(out) + '\n'


class Drafts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_m9_')
        self.root = os.path.join(self.tmp, 'app_b')
        shutil.copytree(FIXTURE, self.root)
        os.makedirs(os.path.join(self.root, '.qa', 'drafts'))
        self.write('.qa/open-questions.md', '| Q-ID | Question | Affects | Asked | Answer | Answered by | Date |\n|---|---|---|---|---|---|---|\n'
                   + ''.join(f'| Q-0{n} | question {n} | SL-UF-0{n + 4} | 2026-12-10 | | | |\n' for n in (1, 2, 3)))
        self.write('.qa/conflicts.md', '| CF-ID | Requirement IDs | Claims | Status | Resolved by |\n|---|---|---|---|---|\n'
                   '| CF-01 | ORD-03, UF-03 | ORD-03 details; UF-03 list only | open | |\n')
        self.write('.qa/drafts/orders-user-flow.md', draft_text())
        self.index()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, text, mode='w'):
        with open(os.path.join(self.root, rel), mode, encoding='utf-8') as f:
            f.write(text)

    def run_script(self, script, *args):
        p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', os.path.join(SCRIPTS, script), *args],
                           capture_output=True, text=True, encoding='utf-8', cwd=self.root,
                           env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        return p.returncode, p.stdout, p.stderr

    def index(self):
        code, out, err = self.run_script('index_sources.py', '--out', '.qa/index/sources.json')
        self.assertEqual(code, 0, out + err)

    def approve(self, *ids):
        code, out, err = self.run_script('readiness_check.py', 'hash', *ids)
        self.assertEqual(code, 0, out + err)
        rows = ''.join(f'| {m.group(1)} | {m.group(2)} | requirement | Product owner | 2026-12-10 | {m.group(3)} | |\n'
                       for m in re.finditer(r'^(\S+)\s+source (\S+) .* hash ([0-9a-f]{12})$', out, re.M))
        path = os.path.join(self.root, '.qa', 'approvals.md')
        if not os.path.isfile(path):
            self.write('.qa/approvals.md', '| Statement ID | Source | Scope | Approver | Date | Hash | Note |\n|---|---|---|---|---|---|---|\n')
        self.write('.qa/approvals.md', rows, 'a')

    def register_draft(self):
        path = os.path.join(self.root, '.qa', 'project.toml')
        with open(path, encoding='utf-8') as f:
            text = f.read()
        self.write('.qa/project.toml', text.replace('docs = [\n', 'docs = [\n' + DRAFT_SOURCE, 1))
        self.index()

    def lint(self):
        return self.run_script('draft_lint.py')

    def test_every_class_clean_once_confirmed_source_is_approved(self):
        code, out, _ = self.lint()
        self.assertEqual(code, 1)
        self.assertIn('SL-UF-01 is CONFIRMED but ORD-01 is OUTDATED/UNKNOWN APPROVAL', out)
        self.approve('ORD-01')
        code, out, err = self.lint()
        self.assertEqual(code, 0, out + err)
        self.assertIn('CONFIRMED 1, OBSERVED (code) 1, OBSERVED (API) 1, OBSERVED (device) 1, INFERRED 1, UNKNOWN 1, '
                      'CONFLICT 1, NEEDS PRODUCT DECISION 1; clean', out)

    def test_draft_is_never_approved(self):
        self.approve('ORD-01')
        self.write('.qa/drafts/orders-user-flow.md', draft_text(status='approved'))
        code, out, _ = self.lint()
        self.assertEqual(code, 1)
        self.assertIn('a draft is never approved', out)

    def test_sources_required_per_class(self):
        self.approve('ORD-01')
        rows = {
            'SL-UF-01': ('x', 'OBSERVED (code)', 'device:shot.png'),
            'SL-UF-02': ('x', 'OBSERVED (code)', 'code:lib/routes.dart:99'),
            'SL-UF-03': ('x', 'OBSERVED (code)', 'code:lib/nope.dart:1'),
            'SL-UF-04': ('x', 'INFERRED', 'q:Q-01'),
            'SL-UF-05': ('x', 'UNKNOWN', 'q:Q-09'),
            'SL-UF-06': ('x', 'CONFLICT', 'cf:CF-07'),
            'SL-UF-07': ('x', 'GUESSED', 'q:Q-01'),
            'SL-UF-08': ('x', 'OBSERVED (API)', 'Orders/Cancel'),
            'bad-id': ('x', 'UNKNOWN', 'q:Q-02'),
        }
        self.write('.qa/drafts/orders-user-flow.md', draft_text(rows) + '| SL-UF-08 | dup | UNKNOWN | q:Q-02 | |\n')
        code, out, _ = self.lint()
        self.assertEqual(code, 1)
        for part in ('SL-UF-01 is OBSERVED (code) but cites no code: source',
                     "code reference 'lib/routes.dart:99' is not an existing path:line",
                     "code reference 'lib/nope.dart:1' is not an existing path:line",
                     'SL-UF-04 is INFERRED but names nothing it was inferred from',
                     'cites Q-09, which is not in open-questions.md',
                     'cites CF-07, which is not in conflicts.md',
                     "class 'GUESSED' is not one of",
                     "source(s) ['Orders/Cancel'] need a prefix",
                     "statement ID 'bad-id' must look like",
                     'duplicate statement ID SL-UF-08'):
            self.assertIn(part, out)

    def test_front_matter(self):
        self.approve('ORD-01')
        self.write('.qa/drafts/orders-user-flow.md', draft_text(feature='', kind='flow'))
        code, out, _ = self.lint()
        self.assertEqual(code, 1)
        self.assertIn('kind must be one of', out)
        self.assertIn('feature is missing', out)

    def test_approval_only_for_confirmed_or_observed(self):
        self.approve('ORD-01')
        self.register_draft()
        self.approve('SL-UF-02')                 # OBSERVED: the user confirms the behavior is intended
        code, out, err = self.lint()
        self.assertEqual(code, 0, out + err)
        self.approve('SL-UF-05')                 # INFERRED: never approved as it is
        code, out, _ = self.lint()
        self.assertEqual(code, 1)
        self.assertIn('SL-UF-05 is INFERRED but approvals.md has a row for it', out)

    def test_approved_draft_statement_feeds_readiness(self):
        self.approve('ORD-01')
        self.register_draft()
        self.approve('SL-UF-03')
        self.write('docs/qa-test-cases.md', '| SL-TC-010 | Order details opens | SL-UF-03 |\n', 'a')
        self.index()
        code, out, err = self.run_script('readiness_check.py', 'check', '--tc', 'SL-TC-010')
        self.assertEqual(code, 0, out + err)
        self.assertIn('READY 1, BLOCKED 0', out)

    def test_general_approval_rejected(self):
        self.write('.qa/approvals.md', '| Statement ID | Source | Scope | Approver | Date | Hash | Note |\n|---|---|---|---|---|---|---|\n'
                                       '| all | draft-orders-uf | requirement | PO | 2026-12-10 | aaaaaaaaaaaa | approve the draft |\n')
        code, out, _ = self.lint()
        self.assertEqual(code, 1)
        self.assertIn('one ID per row', out)

    def test_no_drafts_is_input_problem(self):
        os.remove(os.path.join(self.root, '.qa', 'drafts', 'orders-user-flow.md'))
        self.assertEqual(self.lint()[0], 2)


if __name__ == '__main__':
    unittest.main()
