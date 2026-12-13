"""Tests for usage_report.py: dedupe by message.id, main vs subagents, formula, flags, proxy."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'scripts'))
import usage_report  # noqa: E402


def assistant(mid, inp, cr, cc, out, ts='2026-12-10T10:00:00Z', iterations=1, model='m-1'):
    usage = {'input_tokens': inp, 'cache_read_input_tokens': cr, 'cache_creation_input_tokens': cc,
             'output_tokens': out, 'output_tokens_details': {'thinking_tokens': out},
             'cache_creation': {'ephemeral_5m_input_tokens': cc, 'ephemeral_1h_input_tokens': 0},
             'iterations': [{'input_tokens': inp, 'output_tokens': out}] * iterations}
    return {'type': 'assistant', 'timestamp': ts, 'message': {'id': mid, 'model': model, 'usage': usage}}


def tool_result(text, ts='2026-12-10T10:00:01Z'):
    return {'type': 'user', 'timestamp': ts,
            'message': {'content': [{'type': 'tool_result', 'content': text}]}}


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


class UsageReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_m16_')
        self.main = os.path.join(self.tmp, 'sess.jsonl')
        self.sub_dir = os.path.join(self.tmp, 'sess', 'subagents')
        os.makedirs(self.sub_dir)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, path, records, extra=''):
        with open(path, 'w', encoding='utf-8') as f:
            for r in records:
                f.write(json.dumps(r) + '\n')
            f.write(extra)

    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = usage_report.main(list(args))
        return code, buf.getvalue()

    def test_dedupe_and_formula(self):
        # msg A appears on two lines (one message, several content blocks): counted once.
        self.write(self.main, [assistant('A', 2, 100, 50, 10), assistant('A', 2, 100, 50, 10),
                               assistant('B', 3, 200, 0, 20), tool_result('x' * 40)])
        r = usage_report.read_transcript(__import__('pathlib').Path(self.main))
        t = r['totals']
        self.assertEqual(t['requests'], 2)
        self.assertEqual((t['uncached_input'], t['cache_read_input'], t['cache_creation_input'], t['output']),
                         (5, 300, 50, 30))
        self.assertEqual(t['total_processed_input'], 355)
        self.assertEqual(t['total'], 385)  # thinking / cache_creation.* / iterations never added
        self.assertEqual(r['duplicate_ids_with_different_usage'], 0)
        self.assertGreater(r['output_size_proxy']['tool_result_bytes'], 40)
        self.assertIn('not tokens', r['output_size_proxy']['label'])

    def test_conflicting_duplicate_and_multi_iteration_flagged(self):
        self.write(self.main, [assistant('A', 1, 1, 1, 1), assistant('A', 9, 9, 9, 9),
                               assistant('C', 1, 0, 0, 1, iterations=3)], extra='{not json\n')
        r = usage_report.read_transcript(__import__('pathlib').Path(self.main))
        self.assertEqual(r['totals']['requests'], 2)
        self.assertEqual(r['totals']['uncached_input'], 2)  # first occurrence kept
        self.assertEqual(r['duplicate_ids_with_different_usage'], 1)
        self.assertEqual(r['multi_iteration_requests'], ['C'])
        self.assertEqual(r['unreadable_lines'], 1)

    def test_main_and_subagents_separate(self):
        self.write(self.main, [assistant('A', 1, 10, 0, 1)])
        self.write(os.path.join(self.sub_dir, 'agent-1.jsonl'), [assistant('S1', 5, 0, 100, 7)])
        self.write(os.path.join(self.sub_dir, 'agent-2.jsonl'), [assistant('S2', 5, 0, 100, 7)])
        out = os.path.join(self.tmp, 'out', 'usage.json')
        code, text = self.run_cli(self.main, '--out', out)
        self.assertEqual(code, 0)
        rep = load(out)
        self.assertEqual(rep['main_session']['totals']['total'], 12)
        self.assertEqual(len(rep['subagents']), 2)
        self.assertEqual(rep['subagents_totals']['total'], 224)
        self.assertNotIn('grand_total', json.dumps(rep))
        self.assertIn('main session: requests=1', text)
        self.assertIn('subagents (2 files)', text)
        code, _ = self.run_cli(self.main, '--no-subagents', '--out', out)
        self.assertEqual(load(out)['subagents'], [])

    def test_window(self):
        self.write(self.main, [assistant('A', 1, 0, 0, 1, ts='2026-12-10T09:00:00Z'),
                               assistant('B', 2, 0, 0, 2, ts='2026-12-10T10:30:00Z'),
                               assistant('C', 4, 0, 0, 4, ts='2026-12-10T12:00:00Z')])
        r = usage_report.read_transcript(__import__('pathlib').Path(self.main),
                                         since='2026-12-10T10:00:00Z', until='2026-12-10T12:00:00Z')
        self.assertEqual(r['totals']['requests'], 1)
        self.assertEqual(r['totals']['total'], 4)
        # Fractional seconds and other offsets compare as times, not as text.
        self.write(self.main, [assistant('D', 1, 0, 0, 1, ts='2026-12-10T10:00:00.500Z'),
                               assistant('E', 1, 0, 0, 1, ts='2026-12-10T12:30:00+02:00')])
        r = usage_report.read_transcript(__import__('pathlib').Path(self.main),
                                         since='2026-12-10T10:00:00Z', until='2026-12-10T11:00:00Z')
        self.assertEqual(r['totals']['requests'], 2)
        code, text = self.run_cli(self.main, '--since', 'yesterday')
        self.assertEqual(code, 2)
        self.assertIn('not an ISO-8601 time', text)

    def test_input_problems(self):
        code, text = self.run_cli(os.path.join(self.tmp, 'missing.jsonl'))
        self.assertEqual(code, 2)
        self.write(self.main, [tool_result('x')])
        code, text = self.run_cli(self.main)
        self.assertEqual(code, 2)
        self.assertIn('no assistant usage', text)
        code, _ = self.run_cli(self.main, '--subagents-dir', os.path.join(self.tmp, 'nope'))
        self.assertEqual(code, 2)


if __name__ == '__main__':
    unittest.main()
