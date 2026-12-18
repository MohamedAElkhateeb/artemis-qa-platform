"""Tests for cleanup_run.py: dry run first, never evidence, git safety (D14). Needs git (skipped, not passed, without it)."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), 'scripts')
FIXTURE = os.path.join(HERE, 'fixtures', 'app_b')
HAS_GIT = shutil.which('git') is not None


def git(root, *args):
    return subprocess.run(['git', *args], cwd=root, capture_output=True, text=True,
                          env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'})


@unittest.skipUnless(HAS_GIT, 'git not available')
class Cleanup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_m15_')
        self.root = os.path.join(self.tmp, 'app_b')
        shutil.copytree(FIXTURE, self.root)
        git(self.root, 'init', '-q')
        self.write('.gitignore', 'qa/\n')
        run_dir = os.path.join(self.root, 'qa', 'run-2026-12-10-uat')
        for rel, text in (('qa/run-2026-12-10-uat/evidence/SL-TC-001/list.png', 'png'),
                          ('qa/run-2026-12-10-uat/results.json', '{}'), ('qa/run-2026-12-10-uat/run_env.json', '{}'),
                          ('qa/run-2026-12-10-uat/report/summary.html', 'x'), ('qa/run-2026-12-10-uat/perf/perf.json', '{}'),
                          ('qa/run-2026-12-10-uat/.results-abc.tmp', 'partial'),
                          ('qa/_staging/device_state.json', '{}'), ('qa/_staging/evidence/ENV-CHECK/api.json', '{}')):
            self.write(rel, text)
        self.run_dir = run_dir

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

    def cleanup(self, *args):
        p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', os.path.join(SCRIPTS, 'cleanup_run.py'), *args],
                           capture_output=True, text=True, encoding='utf-8', cwd=self.root,
                           env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        return p.returncode, p.stdout, p.stderr

    def files(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.root).replace('\\', '/')
                      for d, _, fs in os.walk(os.path.join(self.root, 'qa')) for f in fs)

    def test_dry_run_changes_nothing(self):
        before = self.files()
        code, out, err = self.cleanup()
        self.assertEqual(code, 0, out + err)
        for item in ('would remove qa/_staging/device_state.json', 'would remove qa/_staging/evidence',
                     'would remove qa/run-2026-12-10-uat/.results-abc.tmp'):
            self.assertIn(item, out)
        self.assertNotIn('list.png', out)
        self.assertNotIn('results.json', out)
        self.assertIn('nothing removed', out)
        self.assertIn('git safety: qa/ is ignored and nothing under it is tracked', out)
        self.assertEqual(self.files(), before)

    def test_apply_keeps_run_data(self):
        code, out, err = self.cleanup('--apply')
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.files(), ['qa/run-2026-12-10-uat/evidence/SL-TC-001/list.png', 'qa/run-2026-12-10-uat/perf/perf.json',
                                        'qa/run-2026-12-10-uat/report/summary.html', 'qa/run-2026-12-10-uat/results.json',
                                        'qa/run-2026-12-10-uat/run_env.json'])
        self.assertIn('nothing to clean', self.cleanup()[1])

    def test_clean_clone_without_ignore_rule(self):
        os.remove(os.path.join(self.root, '.gitignore'))
        code, out, _ = self.cleanup()
        self.assertEqual(code, 1)
        self.assertIn('GIT SAFETY: qa/ is not git-ignored', out)
        self.assertIn('init_run.py refuses to create a run', out)

    def test_tracked_run_data(self):
        git(self.root, 'add', '-f', 'qa/run-2026-12-10-uat/results.json')
        code, out, _ = self.cleanup()
        self.assertEqual(code, 1)
        self.assertIn('1 file(s) under qa/ are tracked by git', out)

    def test_guard(self):
        sys.path.insert(0, SCRIPTS)
        import cleanup_run
        runs = os.path.join(self.root, 'qa')
        self.assertTrue(cleanup_run.protected(os.path.join(runs, 'run-2026-12-10-uat', 'evidence', 'x', '.results-1.tmp'), runs))
        self.assertTrue(cleanup_run.protected(os.path.join(runs, 'run-2026-12-10-uat', 'results.json'), runs))
        self.assertFalse(cleanup_run.protected(os.path.join(runs, 'run-2026-12-10-uat', '.results-1.tmp'), runs))
        self.assertFalse(cleanup_run.protected(os.path.join(runs, '_staging', 'evidence'), runs))


if __name__ == '__main__':
    unittest.main()
