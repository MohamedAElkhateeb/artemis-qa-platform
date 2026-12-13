"""The generated test-case ID format is one format everywhere: <id_prefix>-TC-NNN.

catalog_lint.py enforces it; the profile template, the schema description, the catalog template and
reference 07 must describe the same format, and the template's own prefix must produce IDs the lint
accepts. Synthetic fixture only."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
SCRIPTS = os.path.join(PLUGIN, 'scripts')
FIXTURE = os.path.join(HERE, 'fixtures', 'app_b')


def read(rel):
    with open(os.path.join(PLUGIN, rel), encoding='utf-8') as f:
        return f.read()


class IdFormat(unittest.TestCase):
    def test_docs_describe_the_enforced_format(self):
        for rel in ('templates/project.toml', 'schemas/project.schema.json'):
            text = read(rel)
            self.assertIn('<id_prefix>-TC-NNN', text, rel)
            self.assertNotIn('<FEAT>', text, rel)
        self.assertIn('<catalog.id_prefix>-TC-NNN', read('references/07-test-case-generation.md'))
        self.assertIn('### <PREFIX>-TC-001', read('templates/catalog-feature.md'))
        self.assertIn("-TC-\\d{{3}}$')", read('scripts/catalog_lint.py'))

    def test_template_prefix_is_valid_and_accepted_by_the_lint(self):
        with open(os.path.join(PLUGIN, 'templates', 'project.toml'), 'rb') as f:
            prefix = tomllib.load(f)['catalog']['id_prefix']
        self.assertRegex(prefix, r'^[A-Z][A-Z0-9]{1,9}$')
        tmp = tempfile.mkdtemp(prefix='fqa_idfmt_')
        try:
            root = os.path.join(tmp, 'app')
            shutil.copytree(FIXTURE, root)
            prof = os.path.join(root, '.qa', 'project.toml')
            with open(prof, encoding='utf-8') as f:
                text = f.read()
            with open(prof, 'w', encoding='utf-8') as f:
                f.write(re.sub(r'id_prefix = "[A-Z0-9]+"', f'id_prefix = "{prefix}"', text))
            env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}

            def run(*args):
                p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', *args], cwd=root, env=env,
                                   capture_output=True, text=True, encoding='utf-8')
                return p.returncode, p.stdout + p.stderr

            code, out = run(os.path.join(SCRIPTS, 'index_sources.py'), '--out', '.qa/index/sources.json')
            self.assertEqual(code, 0, out)
            os.makedirs(os.path.join(root, '.qa', 'catalog'))

            def lint(tc):
                with open(os.path.join(root, '.qa', 'catalog', 'orders.md'), 'w', encoding='utf-8') as f:
                    f.write(f'# Test cases: Orders\n\n### {tc} — Orders list loads\n\n| Field | Value |\n|---|---|\n'
                            '| Feature | Orders |\n| Type | rule |\n| Priority | High |\n| Requirements | ORD-01 |\n'
                            '| Preconditions | Logged in. |\n| Test Data | - |\n| Steps | 1. Open Orders |\n'
                            '| Steps Sources | - |\n| Expected Result | Newest first. [ORD-01] |\n'
                            '| Expected Sources | ORD-01 |\n| Mutation | none |\n| Status | blocked |\n| Notes | - |\n')
                return run(os.path.join(SCRIPTS, 'catalog_lint.py'))

            code, out = lint(f'{prefix}-TC-001')
            self.assertEqual(code, 0, out)
            code, out = lint(f'{prefix}-ORD-001')          # the old <PREFIX>-<FEAT>-NNN wording
            self.assertEqual(code, 1, out)
            self.assertIn(f'ID must look like {prefix}-TC-001', out)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
