"""Regression tests for the project-term guard (test_core_guards): generic host labels such as
`uat-api` are not project terms; distinctive values (company / product labels, full hosts) are,
and their leakage into the Core is still detected. Synthetic names only."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_core_guards as g  # noqa: E402


def write_profile(root, text, app=None):
    folder = os.path.join(root, '.qa', app) if app else os.path.join(root, '.qa')
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 'project.toml'), 'w', encoding='utf-8') as f:
        f.write(text)


PROFILE = '''schema_version = 1
[project]
app_id = "com.zentrocorp.fieldapp"
display_name = "Zentro Field"
platform = "android"
[environments]
default = "uat"
production_hosts = ["api.zentrocorp.example"]
ignored_host_prefixes = ["cms"]
[environments.targets.uat]
hosts = ["uat-api.zentrocorp.example", "qa-api-v2.example.net"]
[runs]
dir = "qa"
[capture]
adapter = "pretty_dio"
[report]
name_prefix = "Zentro"
'''


class GuardTerms(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_guard_')
        write_profile(self.tmp, PROFILE)
        self.terms = g.profile_terms([self.tmp])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_generic_labels_are_not_terms(self):
        for generic in ('uat-api', 'qa-api-v2', 'cms', 'api', 'example', 'net', 'qa-api-v2.example.net'):
            self.assertNotIn(generic, self.terms)
        for word in ('uat-api', 'staging-api', 'dev_api', 'api-v2', 'uat.api', 'sandbox-gateway'):
            self.assertTrue(g.is_generic(word), word)

    def test_distinctive_values_stay_terms(self):
        for kept in ('zentrocorp', 'fieldapp', 'Zentro', 'Zentro Field', 'com.zentrocorp.fieldapp',
                     'api.zentrocorp.example', 'uat-api.zentrocorp.example'):
            self.assertIn(kept, self.terms)
        for word in ('uat-zentro', 'zentrocorp-api', 'shoplite'):
            self.assertFalse(g.is_generic(word), word)

    def test_leak_detected_generic_label_not(self):
        files = {'references/x.md': 'Call uat-api.example.net and cms hosts.',
                 'scripts/y.py': "HOST = 'uat-api.zentrocorp.example'",
                 'templates/z.toml': 'name_prefix = "zentro"'}
        found = g.leaks(files, self.terms)
        self.assertNotIn('references/x.md', {f for f, _ in found})
        self.assertIn(('scripts/y.py', 'uat-api.zentrocorp.example'), found)
        self.assertIn(('scripts/y.py', 'zentrocorp'), found)
        self.assertIn(('templates/z.toml', 'Zentro'), found)

    def test_monorepo_app_folder_is_a_term(self):
        write_profile(self.tmp, PROFILE.replace('Zentro', 'Kestrel').replace('zentrocorp', 'kestrelco'),
                      app='kestrel_driver')
        terms = g.profile_terms([self.tmp])
        self.assertIn('kestrel_driver', terms)
        self.assertIn('kestrelco', terms)
        self.assertIn('zentrocorp', terms)

    def test_template_profile_has_no_terms(self):
        root = os.path.join(self.tmp, 'tpl')
        with open(os.path.join(g.SKILL, 'templates', 'project.toml'), encoding='utf-8') as f:
            write_profile(root, f.read())
        self.assertEqual(g.profile_terms([root]), [])
        # and the real Core carries no leak of the template's own (generic) values
        self.assertEqual(g.leaks(dict(g.core_files()), g.profile_terms([root])), [])


if __name__ == '__main__':
    unittest.main()
