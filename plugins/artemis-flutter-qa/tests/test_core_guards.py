"""N8 static guards for the Core (this plugin folder: skills/flutter-qa/SKILL.md plus references/,
scripts/, schemas/, templates/, tests/).

- SKILL.md stays small (<= 250 lines) and keeps its frontmatter name.
- No project-specific content: forbidden terms are derived from every project profile found
  (.qa/project.toml, .qa/<app>/project.toml) - app id, names, hosts, tenant header, app folder.
  A value made only of generic environment / infrastructure words (for example the host label
  `uat-api`, which the templates use too) identifies no project and is not a forbidden term; a value
  with at least one distinctive part (a company or product label, a full host name) always is.
- No personal machine paths and no Arabic-script characters (Core files are English; Arabic
  pattern words in scripts are written as escapes).
- The reference index in SKILL.md matches the files in references/.

Run:  python -I -B -X utf8 -m unittest discover -s <skill>/tests -v
"""
import os
import re
import tomllib
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)                                  # the plugin root
SKILL_MD = 'skills/flutter-qa/SKILL.md'                        # relative to the plugin root
TEXT_EXT = {'.md', '.py', '.json', '.toml', '.txt', '.sh', '.yaml', '.yml', '.html', '.css', '.js', '.csv'}
GENERIC = {'android', 'example', 'staging', 'production', 'prod', 'test', 'tests', 'debug', 'release',
           'mobile', 'server', 'backend', 'portal', 'admin', 'online', 'service', 'services', 'account',
           'customer', 'main', 'flutter', 'app', 'apps', 'com', 'net', 'org'}
# Environment and infrastructure words used in host labels and ids. A term whose every part
# (split on - _ . and spaces) is one of these, a number, or at most 3 characters long names no project.
GENERIC_PARTS = GENERIC | {
    'uat', 'dev', 'develop', 'development', 'sit', 'stg', 'stage', 'preprod', 'live', 'sandbox', 'demo',
    'beta', 'alpha', 'testing', 'internal', 'local', 'localhost', 'apis', 'gateway', 'auth', 'static',
    'assets', 'media', 'images', 'files', 'public', 'private', 'core', 'data', 'host', 'node', 'cloud',
    'mock'}

# Built by concatenation so this file does not match its own patterns.
PERSONAL_PATHS = [
    re.compile(r'[A-Za-z]:[\\/]+' + 'Us' + r'ers[\\/]+[A-Za-z]', re.I),
    re.compile('/' + 'Us' + r'ers/[A-Za-z]'),
    re.compile('/' + 'ho' + r'me/[A-Za-z]'),
    re.compile('App' + 'Data', re.I),
]
ARABIC = re.compile('[' + chr(0x0600) + '-' + chr(0x06FF) + chr(0x0750) + '-' + chr(0x077F)
                    + chr(0xFB50) + '-' + chr(0xFDFF) + chr(0xFE70) + '-' + chr(0xFEFF) + ']')


def core_files():
    for dirpath, dirnames, filenames in os.walk(SKILL):
        dirnames[:] = [d for d in dirnames if d != '__pycache__']
        for name in filenames:
            if os.path.splitext(name)[1].lower() in TEXT_EXT:
                path = os.path.join(dirpath, name)
                with open(path, encoding='utf-8') as f:
                    yield os.path.relpath(path, SKILL).replace('\\', '/'), f.read()


def project_roots():
    roots = {os.path.abspath(os.getcwd())}
    parent = os.path.dirname(SKILL)                       # .../.claude/skills
    if os.path.basename(os.path.dirname(parent)) == '.claude':
        roots.add(os.path.dirname(os.path.dirname(parent)))
    return roots


def is_generic(term):
    """True when every part of the term is a generic word, a number or at most 3 characters long."""
    parts = [x for x in re.split(r'[-_.\s]+', term.lower()) if x]
    return all(x in GENERIC_PARTS or x.isdigit() or len(x) <= 3 for x in parts)


def raw_profile_values(d, app=None):
    """Every candidate value of one parsed profile, before the generic filter."""
    values = {app} if app else set()
    proj, env = d.get('project', {}), d.get('environments', {})
    values.update(filter(None, [proj.get('app_id'), proj.get('display_name'),
                                d.get('report', {}).get('name_prefix'),
                                d.get('capture', {}).get('tenant_header')]))
    values.update(str(proj.get('app_id', '')).split('.'))
    hosts = list(env.get('production_hosts', []))
    for t in env.get('targets', {}).values():
        hosts += t.get('hosts', [])
    for h in hosts:
        values.add(h)
        values.update(h.split('.'))
    values.update(env.get('ignored_host_prefixes', []))
    return {v for v in values if isinstance(v, str) and v}


def distinctive(values):
    """The forbidden terms: 4+ characters and not made only of generic parts."""
    return sorted(v for v in values if len(v) >= 4 and v.lower() not in GENERIC and not is_generic(v))


def profiles(roots=None):
    """[(app or None, parsed profile)] for every project profile under the roots."""
    out = []
    for root in sorted(roots if roots is not None else project_roots()):
        qa = os.path.join(root, '.qa')
        if not os.path.isdir(qa):
            continue
        found = [(None, os.path.join(qa, 'project.toml'))]
        found += [(n, os.path.join(qa, n, 'project.toml')) for n in sorted(os.listdir(qa))]
        for app, path in found:
            if os.path.isfile(path):
                with open(path, 'rb') as f:
                    out.append((app, tomllib.load(f)))
    return out


def profile_terms(roots=None):
    """Distinctive values from every project profile found next to this Core."""
    values = set()
    for app, d in profiles(roots):
        values |= raw_profile_values(d, app)
    return distinctive(values)


def leaks(files, terms):
    """[(file, term)] for every forbidden term found (case-insensitive) in {file: text}."""
    return [(rel, t) for rel, text in sorted(files.items()) for t in terms if t.lower() in text.lower()]


class CoreGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = dict(core_files())

    def test_skill_md_size_and_name(self):
        text = self.files[SKILL_MD]
        self.assertLessEqual(len(text.splitlines()), 250)
        self.assertRegex(text, r'\A---\nname: flutter-qa\n')

    def test_no_project_specific_terms(self):
        found = leaks(self.files, profile_terms())
        self.assertEqual(found, [], 'project values in the Core: '
                         + '; '.join(f'{rel} contains project value {t!r}' for rel, t in found))

    def test_no_personal_paths(self):
        for rel, text in self.files.items():
            for rx in PERSONAL_PATHS:
                with self.subTest(file=rel, pattern=rx.pattern):
                    self.assertIsNone(rx.search(text), f'{rel}: personal machine path')

    def test_no_arabic_characters(self):
        for rel, text in self.files.items():
            with self.subTest(file=rel):
                m = ARABIC.search(text)
                self.assertIsNone(m, f'{rel}: Arabic character at offset {m.start() if m else -1}')

    def test_no_former_repository_references(self):
        # The standalone repositories were merged into this repository: no install id, marketplace or
        # URL may point at them or at the former private host. Built by concatenation so this file does not match.
        former = ['_git/' + 'artemis-flutter-qa', '_git/' + 'artemis-setup', 'dev.azure' + '.com/',
                  'artemis-flutter-qa@' + 'artemis-flutter-qa', 'artemis-setup@' + 'artemis-setup']
        for rel, text in self.files.items():
            for term in former:
                with self.subTest(file=rel, term=term):
                    self.assertNotIn(term, text, f'{rel} names a deleted repository')
        manifest = self.files['.claude-plugin/plugin.json']
        self.assertRegex(manifest, r'"repository": "https://github\.com/MohamedAElkhateeb/artemis-qa-platform"')

    def test_reference_index_matches_files(self):
        text = self.files[SKILL_MD]
        listed = dict(re.findall(r'^\| `references/([\w.-]+\.md)` \|.*\| (available|planned)[^|]*\|$', text, re.M))
        on_disk = {n for n in os.listdir(os.path.join(SKILL, 'references')) if n.endswith('.md')}
        for name in on_disk:
            with self.subTest(file=name):
                self.assertEqual(listed.get(name), 'available', f'references/{name} must be indexed as available')
        for name, status in listed.items():
            if status == 'available':
                with self.subTest(file=name):
                    self.assertIn(name, on_disk)

    def test_guard_sees_profile_terms_when_a_profile_exists(self):
        # Self-check: every profile found is parsed into candidate values, and the forbidden terms
        # are exactly its distinctive values (the guard is never silently blind).
        terms = profile_terms()
        for app, d in profiles():
            with self.subTest(app=app):
                values = raw_profile_values(d, app)
                self.assertTrue(values, 'a profile was found but no value was read from it')
                self.assertTrue(set(distinctive(values)) <= set(terms))


if __name__ == '__main__':
    unittest.main()
