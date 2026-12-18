"""Tests for discover_project.py and index_sources.py on a temporary copy of Fixture B (synthetic ShopLite app).

The fixture has no .env file; one is written into the copy at runtime, and its values must never appear
in any output. Nothing is written into the fixture itself.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, 'scripts')
FIXTURE = os.path.join(HERE, 'fixtures', 'app_b')
sys.path.insert(0, SCRIPTS)
import index_sources  # noqa: E402

PIN_VALUE = 'fixture-device-serial-7731'
TOKEN_VALUE = 'fixture-token-value-q9w8e7'


def run(script, *args, cwd=None):
    p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', os.path.join(SCRIPTS, script), *args],
                       capture_output=True, text=True, encoding='utf-8', cwd=cwd,
                       env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    return p.returncode, p.stdout, p.stderr


def tree_hash(root):
    h = hashlib.sha256()
    for d, dirs, files in sorted(os.walk(root)):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(d, f)
            h.update(os.path.relpath(p, root).encode())
            with open(p, 'rb') as fh:
                h.update(fh.read())
    return h.hexdigest()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='fqa_m7_')
        self.root = os.path.join(self.tmp, 'app_b')
        shutil.copytree(FIXTURE, self.root)
        self.out = os.path.join(self.tmp, 'out')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class Discover(Base):
    def setUp(self):
        super().setUp()
        with open(os.path.join(self.root, '.env'), 'w', encoding='utf-8') as f:
            f.write(f'# local settings\nARTEMIS_DEVICE_ID={PIN_VALUE}\nexport API_TOKEN="{TOKEN_VALUE}"\n')
        self.before = tree_hash(self.root)
        self.code, self.stdout, self.stderr = run('discover_project.py', '--root', self.root,
                                                  '--out', os.path.join(self.out, 'd.json'), '--md', os.path.join(self.out, 'd.md'))
        with open(os.path.join(self.out, 'd.json'), encoding='utf-8') as f:
            self.raw = f.read()
        self.inv = json.loads(self.raw)
        with open(os.path.join(self.out, 'd.md'), encoding='utf-8') as f:
            self.md = f.read()

    def test_env_values_never_appear(self):
        self.assertEqual(self.code, 0, self.stderr)
        for text in (self.raw, self.md, self.stdout, self.stderr):
            self.assertNotIn(PIN_VALUE, text)
            self.assertNotIn(TOKEN_VALUE, text)
        env = self.inv['env_files']
        self.assertEqual([e['path'] for e in env], ['.env'])
        self.assertEqual(env[0]['keys'], ['ARTEMIS_DEVICE_ID', 'API_TOKEN'])
        self.assertEqual(env[0]['device_pin_keys'], ['ARTEMIS_DEVICE_ID'])

    def test_pin_warning(self):
        self.assertTrue(any('ARTEMIS_DEVICE_ID' in w and 'values not read' in w for w in self.inv['warnings']))
        self.assertIn('WARNING:', self.stdout)

    def test_read_only(self):
        self.assertEqual(tree_hash(self.root), self.before)

    def test_app_facts(self):
        self.assertEqual(len(self.inv['apps']), 1)
        a = self.inv['apps'][0]
        self.assertEqual((a['name'], a['version'], a['flutter_version']), ('shop_lite', '2.1.0+7', '3.24.3'))
        self.assertEqual(a['android']['application_id'], 'com.example.shoplite')
        self.assertEqual(sorted(a['android']['flavors']), ['prod', 'uat'])
        self.assertEqual(a['capture_adapter_candidate'], 'pretty_dio')
        self.assertIn('dio', a['http_libraries'])

    def test_hosts_are_candidates_with_commented_refs(self):
        hosts = {h['host']: h for h in self.inv['apps'][0]['candidate_hosts']}
        for h in ('uat-api.shoplite.example', 'api.shoplite.example', 'cms.shoplite.example', 'old-api.shoplite.example'):
            self.assertIn(h, hosts)
            self.assertIn(h, self.inv['question_for_user'])
        self.assertEqual(hosts['old-api.shoplite.example']['refs'], 0)
        self.assertGreaterEqual(hosts['old-api.shoplite.example']['commented_refs'], 1)
        self.assertNotIn('production', json.dumps(hosts).lower())    # nothing classified here
        self.assertIn('unknown (STOP)', self.inv['question_for_user'])

    def test_docs_and_catalog(self):
        paths = {d['path'] for d in self.inv['docs']}
        self.assertTrue({'docs/business-logic.md', 'docs/user-flow.md', 'docs/decisions.md', 'docs/qa-test-cases.md'} <= paths)
        cats = self.inv['catalog_candidates']
        self.assertEqual([(c['path'], c['test_case_ids']) for c in cats], [('docs/qa-test-cases.md', 3)])
        self.assertEqual(self.inv['qa_profiles'], ['.qa/project.toml'])

    def test_routes_and_endpoints(self):
        a = self.inv['apps'][0]
        self.assertTrue({'/orders', '/orders/details', '/cart', '/home'} <= set(a['routes']['sample']))
        self.assertGreaterEqual(a['endpoints']['count'], 3)

    def test_deterministic(self):
        code, _, _ = run('discover_project.py', '--root', self.root, '--out', os.path.join(self.out, 'd2.json'))
        self.assertEqual(code, 0)
        with open(os.path.join(self.out, 'd2.json'), encoding='utf-8') as f:
            self.assertEqual(f.read(), self.raw)


class Sections(unittest.TestCase):
    def test_preamble_nesting_and_fences(self):
        lines = ['intro', '# A', 'a', '## A1', '```', '# not a heading', '```', 'x', '# B', 'b']
        secs = index_sources.sections(lines)
        self.assertEqual(secs, [('(preamble)', 0, 1, 1), ('A', 1, 2, 8), ('A1', 2, 4, 8), ('B', 1, 9, 10)])
        self.assertEqual(index_sources.section_of(secs, 6), 'A1')
        self.assertEqual(index_sources.section_of(secs, 3), 'A')

    def test_definition_prefix(self):
        rx = index_sources.DEF_PREFIX
        for prefix in ('', '- **', '| ', '## ', '1. ', '> - ', '* `'):
            self.assertTrue(rx.match(prefix), prefix)
        for prefix in ('Status: approved for ', 'see ', '| SL-TC-001 | Orders list loads | '):
            self.assertFalse(rx.match(prefix), prefix)

    def test_statement_range(self):
        lines = ['# T', '- **R-01** first', '  continued', '  - sub point', 'lazy text', '- **R-02** next', '', 'para']
        secs = index_sources.sections(lines)
        self.assertEqual(index_sources.statement_range(lines, secs, 2), (2, 5))
        self.assertEqual(index_sources.statement_range(lines, secs, 6), (6, 6))
        rows = ['| ID | X |', '|---|---|', '| A-1 | a |', '| A-2 | b |']
        self.assertEqual(index_sources.statement_range(rows, index_sources.sections(rows), 3), (3, 3))

    def test_nested_ids_keep_the_longest(self):
        import re as _re
        rxs = [_re.compile(r'\bUF-\d{2}\b'), _re.compile(r'\bSL-UF-\d{2}\b')]
        self.assertEqual(index_sources.find_ids(rxs, 'see SL-UF-03 and UF-02'), {'SL-UF-03', 'UF-02'})

    def test_no_heading(self):
        self.assertEqual(index_sources.sections(['a', 'b']), [('(preamble)', 0, 1, 2)])


class Index(Base):
    def build(self, name='i.json'):
        path = os.path.join(self.out, name)
        code, out, err = run('index_sources.py', '--root', self.root, '--out', path)
        idx = None
        if os.path.isfile(path):
            with open(path, encoding='utf-8') as f:
                idx = json.load(f)
        return code, out, err, idx, path

    def test_build_summary_and_ids(self):
        before = tree_hash(self.root)
        code, out, err, idx, _ = self.build()
        self.assertEqual(code, 0, err)
        self.assertIn('doc bl: 1 file(s), 4 sections, 5 IDs', out)
        self.assertIn('catalog existing: 1 file(s), 1 sections, 3 IDs', out)
        bl = idx['docs'][0]['files'][0]
        self.assertEqual((bl['ids']['ORD-03']['defined_at'], bl['ids']['ORD-03']['section']), (12, 'Cancellation'))
        self.assertEqual(bl['ids']['ORD-01']['lines'], [3, 7])          # the status line cites it; line 7 defines it
        self.assertEqual(bl['ids']['ORD-01']['defined_at'], 7)
        cat = idx['catalogs'][0]['files'][0]['ids']
        self.assertEqual(cat['SL-TC-003']['defined_at'], 7)
        self.assertEqual(cat['SL-TC-003']['refs'], ['ORD-03'])
        uf = idx['docs'][1]['files'][0]['ids']
        self.assertEqual(uf['UF-03']['statement'], [13, 16])                # a heading: its whole section
        self.assertEqual(idx['docs'][2]['files'][0]['ids']['DEC-01']['refs'], ['ORD-02'])
        self.assertNotIn('ORD-03', cat)                                  # cited only; the catalog pattern is SL-TC
        self.assertEqual(idx['docs'][1]['status_hint'], 'observed')
        self.assertTrue(idx['catalogs'][0]['read_only'])
        self.assertEqual(tree_hash(self.root), before)

    def test_cross_references(self):
        _, _, _, idx, _ = self.build()
        cat = idx['catalogs'][0]['files'][0]['sections'][0]
        self.assertTrue({'ORD-01', 'ORD-02', 'ORD-03', 'SL-TC-001'} <= set(cat['refs']))

    def test_deterministic(self):
        *_, p1 = self.build('a.json')
        *_, p2 = self.build('b.json')
        with open(p1, 'rb') as a, open(p2, 'rb') as b:
            self.assertEqual(a.read(), b.read())

    def test_edit_changes_only_its_section(self):
        *_, old, _ = self.build('a.json')
        bl = os.path.join(self.root, 'docs', 'business-logic.md')
        with open(bl, encoding='utf-8') as f:
            text = f.read()
        with open(bl, 'w', encoding='utf-8') as f:
            f.write(text.replace('The fee amount is TBD.', 'The fee is 10.'))
        *_, new, _ = self.build('b.json')
        o, n = old['docs'][0]['files'][0], new['docs'][0]['files'][0]
        self.assertNotEqual(o['sha256'], n['sha256'])
        changed = [s['title'] for s, t in zip(o['sections'], n['sections']) if s['sha256'] != t['sha256']]
        self.assertEqual(changed, ['ShopLite - Business Logic', 'Cancellation'])   # the parent and the section only
        self.assertNotEqual(o['ids']['ORD-04']['statement_sha256'], n['ids']['ORD-04']['statement_sha256'])
        self.assertEqual(o['ids']['ORD-03']['statement_sha256'], n['ids']['ORD-03']['statement_sha256'])
        self.assertEqual(old['docs'][1], new['docs'][1])

    def test_missing_source_exit_1(self):
        os.remove(os.path.join(self.root, 'docs', 'decisions.md'))
        code, out, _, idx, _ = self.build()
        self.assertEqual(code, 1)
        self.assertIn('MISSING docs decisions: docs/decisions.md', out)
        self.assertEqual(idx['missing'], [{'kind': 'docs', 'id': 'decisions', 'path': 'docs/decisions.md'}])

    def test_bad_profile_exit_2(self):
        with open(os.path.join(self.root, '.qa', 'project.toml'), 'a', encoding='utf-8') as f:
            f.write('\n[surprise]\nkey = 1\n')
        code, _, err, idx, _ = self.build()
        self.assertEqual(code, 2)
        self.assertIsNone(idx)
        self.assertIn('profile problem', err)

    def test_lookup(self):
        *_, path = self.build()
        code, out, _ = run('index_sources.py', '--index', path, '--lookup', 'ORD-03', 'UF-03')
        self.assertEqual(code, 0)
        self.assertIn('ORD-03: bl docs/business-logic.md:10-14 "Cancellation" lines [12] cites ORD-04', out)
        self.assertIn('ORD-03: existing docs/qa-test-cases.md:1-7', out)
        self.assertIn('(cited)', out)
        self.assertIn('UF-03: uf docs/user-flow.md:', out)
        code, out, _ = run('index_sources.py', '--index', path, '--lookup', 'ORD-03', '--defined-only')
        self.assertEqual((code, out.strip()), (0, 'ORD-03: bl docs/business-logic.md:10-14 "Cancellation" lines [12] cites ORD-04'))
        code, out, _ = run('index_sources.py', '--index', path, '--lookup', 'ORD-99')
        self.assertEqual((code, out.strip()), (1, 'ORD-99: NOT IN INDEX'))

    def test_lookup_needs_current_index(self):
        code, _, err = run('index_sources.py', '--lookup', 'ORD-03')
        self.assertEqual(code, 2)
        *_, path = self.build()
        with open(path, encoding='utf-8') as f:
            idx = json.load(f)
        idx['index_version'] = '0'
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(idx, f)
        code, _, err = run('index_sources.py', '--index', path, '--lookup', 'ORD-03')
        self.assertEqual(code, 2)
        self.assertIn('rebuild', err)


if __name__ == '__main__':
    unittest.main()
