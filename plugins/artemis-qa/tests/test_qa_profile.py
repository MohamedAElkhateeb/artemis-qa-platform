"""Unit tests for scripts/qa_profile.py: schema validation, cross-field rules, D24 data bounds,
host classification (rule R), profile discovery and the CLI exit codes.

Run from anywhere:  python -I -B -X utf8 -m unittest discover -s <skill>/tests -v
Generic data only (example.com / example.net); no project values.
"""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import tomllib
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SKILL, 'scripts'))
import qa_profile as qp  # noqa: E402

AR = lambda *cps: ''.join(chr(c) for c in cps)  # noqa: E731 - Arabic text without escapes in the source
AR_MOBILE = AR(0x062C, 0x0648, 0x0627, 0x0644)        # "mobile"
AR_ID = AR(0x0647, 0x0648, 0x064A, 0x0629)            # "identity"
AR_TEXT = AR(0x0639, 0x0645, 0x064A, 0x0644)          # "customer" (no number)


def base_profile():
    return {
        'schema_version': 1,
        'project': {'app_id': 'com.example.app', 'display_name': 'Example', 'platform': 'android'},
        'environments': {
            'default': 'uat',
            'production_hosts': ['example.com'],
            'ignored_host_prefixes': ['cms'],
            'targets': {
                'uat': {'hosts': ['uat-api.example.net'], 'requires_approval': False},
                'staging': {'hosts': ['staging.example.net', 'staging2.example.net'], 'requires_approval': True},
            },
        },
        'runs': {'dir': 'qa'},
        'sources': {
            'docs': [{'id': 'bl', 'kind': 'business_logic', 'path': 'docs/bl.md',
                      'id_patterns': [r'BL-\d+'], 'status_hint': 'unknown', 'note': 'Main rules.'}],
            'catalogs': [{'id': 'main', 'feature': 'Main', 'path': 'docs/qa/main.md',
                          'tc_id_pattern': r'TC-[A-Z]+-\d+', 'read_only': True}],
        },
        'catalog': {'id_prefix': 'TC', 'dir': 'catalog'},
        'capture': {'adapter': 'pretty_dio', 'keep_headers': ['content-type'], 'tenant_header': 'X-Tenant-Id'},
        'report': {'name_prefix': 'Example'},
        'safety': {'no_send': [{'path': '/api/pay/confirm', 'message': 'DO NOT SEND - charges a card.',
                                'evidence': 'docs/pay.md section 2'}]},
        'build': {'instructions': 'Install a debug build.', 'flutter_version': '3.32.0'},
        'account': {'description': 'Test customer account.'},
        'credentials': {'env_vars': ['QA_TEST_PASSWORD']},
    }


def problems_for(mutate):
    d = base_profile()
    mutate(d)
    return qp.validate(d)


def has(problems, *needles):
    return any(all(n in p for n in needles) for p in problems)


class U01ValidProfile(unittest.TestCase):
    def test_base_profile_is_valid(self):
        self.assertEqual(qp.validate(base_profile()), [])

    def test_minimal_profile_is_valid(self):
        d = {k: base_profile()[k] for k in ('schema_version', 'project', 'environments', 'runs', 'capture', 'report')}
        self.assertEqual(qp.validate(d), [])

    def test_analyzer_version_is_set(self):
        self.assertTrue(qp.ANALYZER_VERSION)


class U02Template(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(SKILL, 'templates', 'project.toml'), 'rb') as f:
            self.t = tomllib.load(f)

    def test_template_fails_only_on_empty_production_hosts(self):
        probs = qp.validate(self.t)
        self.assertEqual(len(probs), 1, probs)
        self.assertIn('production_hosts', probs[0])

    def test_template_passes_once_production_is_filled(self):
        t = copy.deepcopy(self.t)
        t['environments']['production_hosts'] = ['example.com']
        self.assertEqual(qp.validate(t), [])

    def test_template_uses_every_schema_section(self):
        schema = qp.load_schema()
        self.assertEqual(set(self.t), set(schema['properties']))


class U03UnknownKeys(unittest.TestCase):
    def test_top_level(self):
        self.assertTrue(has(problems_for(lambda d: d.update(extra=1)), 'extra', 'unknown key'))

    def test_nested(self):
        self.assertTrue(has(problems_for(lambda d: d['project'].update(appid='x')), 'project.appid', 'unknown key'))

    def test_inside_target(self):
        self.assertTrue(has(problems_for(lambda d: d['environments']['targets']['uat'].update(host='x')),
                            'targets.uat.host', 'unknown key'))

    def test_inside_list_item(self):
        self.assertTrue(has(problems_for(lambda d: d['sources']['docs'][0].update(approved=True)),
                            'docs[0].approved', 'unknown key'))


class U04Required(unittest.TestCase):
    def test_each_required_top_level_key(self):
        for key in ('schema_version', 'project', 'environments', 'runs', 'capture', 'report'):
            with self.subTest(key=key):
                self.assertTrue(has(problems_for(lambda d: d.pop(key)), key, 'required'))

    def test_production_hosts_missing_or_empty(self):
        self.assertTrue(has(problems_for(lambda d: d['environments'].pop('production_hosts')), 'production_hosts', 'required'))
        self.assertTrue(has(problems_for(lambda d: d['environments'].update(production_hosts=[])), 'production_hosts', 'at least 1'))

    def test_targets_empty_and_hosts_empty(self):
        self.assertTrue(has(problems_for(lambda d: d['environments'].update(targets={})), 'targets', 'at least 1'))
        self.assertTrue(has(problems_for(lambda d: d['environments']['targets']['uat'].update(hosts=[])), 'uat.hosts', 'at least 1'))


class U05TypesAndEnums(unittest.TestCase):
    def test_types(self):
        self.assertTrue(has(problems_for(lambda d: d.update(schema_version='1')), 'schema_version', 'expected integer'))
        self.assertTrue(has(problems_for(lambda d: d.update(schema_version=True)), 'schema_version', 'expected integer'))
        self.assertTrue(has(problems_for(lambda d: d['environments'].update(production_hosts='example.com')), 'expected array'))
        self.assertTrue(has(problems_for(lambda d: d['environments']['targets']['uat'].update(requires_approval='no')), 'expected boolean'))

    def test_enums(self):
        self.assertTrue(has(problems_for(lambda d: d.update(schema_version=2)), 'schema_version', 'not one of'))
        self.assertTrue(has(problems_for(lambda d: d['project'].update(platform='ios')), 'platform', 'not one of'))
        self.assertTrue(has(problems_for(lambda d: d['capture'].update(adapter='charles')), 'adapter', 'not one of'))

    def test_status_hint_never_approved(self):
        self.assertTrue(has(problems_for(lambda d: d['sources']['docs'][0].update(status_hint='approved')), 'status_hint', 'not one of'))


class U06Patterns(unittest.TestCase):
    def test_bad_values(self):
        cases = [
            (lambda d: d['project'].update(app_id='example'), 'app_id'),
            (lambda d: d['environments'].update(default='UAT'), 'default'),
            (lambda d: d['environments']['targets'].update(UAT={'hosts': ['a.example.net']}), 'name does not match'),
            (lambda d: d['environments']['targets']['uat'].update(hosts=['https://uat-api.example.net']), 'uat.hosts[0]'),
            (lambda d: d['environments']['targets']['uat'].update(hosts=['uat-api.example.net:8080']), 'uat.hosts[0]'),
            (lambda d: d['environments']['targets']['uat'].update(hosts=['UAT-API.example.net']), 'uat.hosts[0]'),
            (lambda d: d['environments'].update(production_hosts=['localhost']), 'production_hosts[0]'),
            (lambda d: d['runs'].update(dir='/abs/qa'), 'runs.dir'),
            (lambda d: d['capture'].update(keep_headers=['Content-Type']), 'keep_headers[0]'),
            (lambda d: d['report'].update(name_prefix='a b'), 'name_prefix'),
            (lambda d: d['safety']['no_send'][0].update(message='Do not use.'), 'no_send[0].message'),
            (lambda d: d['safety']['no_send'][0].update(path='api/pay'), 'no_send[0].path'),
            (lambda d: d['credentials'].update(env_vars=['qa_password']), 'env_vars[0]'),
            (lambda d: d['catalog'].update(id_prefix='tc'), 'id_prefix'),
            (lambda d: d['build'].update(flutter_version='latest'), 'flutter_version'),
        ]
        for mutate, needle in cases:
            with self.subTest(needle=needle):
                self.assertTrue(has(problems_for(mutate), needle), problems_for(mutate))


class U07CrossField(unittest.TestCase):
    def test_default_must_be_a_target(self):
        self.assertTrue(has(problems_for(lambda d: d['environments'].update(default='prod')), 'default', 'not one of the targets'))

    def test_env_host_classified_production(self):
        self.assertTrue(has(problems_for(lambda d: d['environments']['targets']['uat'].update(hosts=['api.example.com'])),
                            'classified as production'))

    def test_env_host_with_ignored_prefix(self):
        self.assertTrue(has(problems_for(lambda d: d['environments']['targets']['uat'].update(hosts=['cms-api.example.net'])),
                            'ignored prefix'))

    def test_duplicate_host_across_targets(self):
        self.assertTrue(has(problems_for(lambda d: d['environments']['targets']['staging'].update(hosts=['uat-api.example.net'])),
                            'also listed'))

    def test_runs_dir_rules(self):
        self.assertTrue(has(problems_for(lambda d: d['runs'].update(dir='qa/../x')), 'runs.dir', '..'))
        self.assertTrue(has(problems_for(lambda d: d['runs'].update(dir='.qa/runs')), 'runs.dir', 'project package'))

    def test_source_paths(self):
        self.assertTrue(has(problems_for(lambda d: d['sources']['docs'][0].update(path='../outside.md')), 'docs[0].path', '..'))
        self.assertTrue(has(problems_for(lambda d: d['sources']['docs'][0].update(path='C:/docs/bl.md')), 'docs[0].path', 'relative'))
        self.assertTrue(has(problems_for(lambda d: d['sources']['catalogs'][0].update(path='/docs/qa.md')), 'catalogs[0].path', 'relative'))

    def test_duplicate_ids_and_no_send_paths(self):
        def dup_doc(d):
            d['sources']['docs'].append(dict(d['sources']['docs'][0]))
        def dup_ns(d):
            d['safety']['no_send'].append(dict(d['safety']['no_send'][0]))
        self.assertTrue(has(problems_for(dup_doc), 'docs[1].id', 'duplicate'))
        self.assertTrue(has(problems_for(dup_ns), 'no_send[1].path', 'duplicate'))

    def test_all_problems_reported_at_once(self):
        def many(d):
            d['project']['app_id'] = 'x'
            d['runs']['dir'] = '../x'
            d['environments']['default'] = 'nope'
        self.assertGreaterEqual(len(problems_for(many)), 3)


class U08Regex(unittest.TestCase):
    def test_invalid_regex_rejected(self):
        self.assertTrue(has(problems_for(lambda d: d['sources']['docs'][0].update(id_patterns=['BL-(\\d+'])), 'invalid regular expression'))
        self.assertTrue(has(problems_for(lambda d: d['sources']['catalogs'][0].update(tc_id_pattern='[')), 'invalid regular expression'))

    def test_regex_fields_are_not_secret_scanned(self):
        pat = r'(?i)password\s*=\s*\S+'
        self.assertEqual(problems_for(lambda d: d['sources']['docs'][0].update(id_patterns=[pat])), [])


SECRETS = {
    'JWT': 'eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0',
    'bearer token': 'Bearer abcdefghijklmnop',
    'token/key value': 'api_key=ABCDEFGHIJKLMNOPQRS',
    'password value': 'password: hunter2',
    'authorization value': 'Authorization: Basicxyz123',
    'private key': '-----BEGIN RSA PRIVATE KEY-----',
}


class U09D24Secrets(unittest.TestCase):
    def test_each_family_rejected_in_free_text(self):
        for name, value in SECRETS.items():
            with self.subTest(name=name):
                probs = problems_for(lambda d: d['build'].update(instructions=f'Install. {value}'))
                self.assertTrue(has(probs, 'build.instructions', name), probs)

    def test_secrets_rejected_in_non_free_text_fields_too(self):
        probs = problems_for(lambda d: d['catalog'].update(dir='x Bearer abcdefghijklmnop'))
        self.assertTrue(has(probs, 'catalog.dir', 'secret'), probs)

    def test_threshold_negatives(self):
        for value in ('Bearer short', 'token=abc', 'password', 'pwd: ab', 'Authorization header is removed',
                      'eyJshort.x', 'see docs/password-reset.md'):
            with self.subTest(value=value):
                self.assertEqual(problems_for(lambda d: d['build'].update(instructions=value)), [])


class U10D24PersonalData(unittest.TestCase):
    POSITIVE = ['Contact qa.lead@example.com', 'Call +966 55 123 4567', 'phone: 0551234567',
                'mobile 0551234567', 'national id 1012345678', f'{AR_MOBILE} 0551234567', f'{AR_ID}: 1012345678']
    NEGATIVE = ['DO NOT SEND - creates a real contract (CTRC_003599).', 'Ticket 12345678 is fixed.',
                'Build 1.0.8+119.', 'sha256 0f1e2d3c4b5a69788796a5b4c3d2e1f00f1e2d3c4b5a69788796a5b4c3d2e1f0',
                'uuid 3f2b8c1e-9a7d-4e21-b5c3-0d8f6a2e4b19', 'Run 2026-12-10 on emulator-5554.',
                f'{AR_TEXT} account', 'Order number 1234567890.', 'TC-HR-16 retest']

    def test_positive_in_free_text(self):
        for value in self.POSITIVE:
            with self.subTest(value=value):
                probs = problems_for(lambda d: d['sources']['docs'][0].update(note=value))
                self.assertTrue(has(probs, 'docs[0].note', 'personal data'), probs)

    def test_negative_in_free_text(self):
        for value in self.NEGATIVE:
            with self.subTest(value=value):
                self.assertEqual(problems_for(lambda d: d['sources']['docs'][0].update(note=value)), [])

    def test_no_send_message_with_ids_passes(self):
        msg = 'DO NOT SEND - submits contract CTRC_003599 for request 1234567890 (real backend write).'
        self.assertEqual(problems_for(lambda d: d['safety']['no_send'][0].update(message=msg)), [])

    def test_personal_scan_only_on_free_text_fields(self):
        # a path is not free text: an e-mail-like value there is not a personal-data finding
        probs = problems_for(lambda d: d['catalog'].update(dir='a@b.example.com'))
        self.assertFalse(has(probs, 'personal data'), probs)


class U11D24Account(unittest.TestCase):
    def test_digits_rejected(self):
        probs = problems_for(lambda d: d['account'].update(description='Customer 0551234567'))
        self.assertTrue(has(probs, 'account.description', '8 or more digits'), probs)

    def test_role_text_passes(self):
        for value in ('Test customer account (individual).', 'Customer with 2 saved addresses.', 'Customer since 2024'):
            with self.subTest(value=value):
                self.assertEqual(problems_for(lambda d: d['account'].update(description=value)), [])

    def test_unlabelled_local_number_in_note_is_a_known_limit(self):
        # D24 known limit: an unlabelled local number in a free-text note (not the account) is accepted
        self.assertEqual(problems_for(lambda d: d['sources']['docs'][0].update(note='Number 0551234567')), [])


def host_profile(**env):
    d = base_profile()
    d['environments'].update(env)
    return d


class U12HostRuleR(unittest.TestCase):
    MATRIX = [
        ('example.com', 'PRODUCTION', None),
        ('EXAMPLE.COM', 'PRODUCTION', None),
        ('  api.example.com  ', 'PRODUCTION', None),
        ('api.example.com:443', 'PRODUCTION', None),
        ('example.com.', 'PRODUCTION', None),
        ('Deep.Api.Example.Com.', 'PRODUCTION', None),
        ('cms.example.com', 'PRODUCTION', None),          # production is checked before ignored
        ('notexample.com', 'UNKNOWN', None),              # label boundary, no substring rule
        ('example.com.attacker.net', 'UNKNOWN', None),
        ('cmsexample.com', 'UNKNOWN', None),              # ignored prefix but contains a production domain
        ('cms.example.net', 'IGNORED', None),
        ('CMS.example.net:8443', 'IGNORED', None),
        ('uat-api.example.net', 'ENV', 'uat'),
        ('UAT-API.Example.Net:8080', 'ENV', 'uat'),
        (' staging2.example.net ', 'ENV', 'staging'),
        ('uat-api.example.net.', 'UNKNOWN', None),        # trailing dot stripped for production only
        ('api.uat-api.example.net', 'UNKNOWN', None),     # environment = exact match
        ('other.example.net', 'UNKNOWN', None),
        ('', 'EMPTY', None),
        ('   ', 'EMPTY', None),
        (None, 'EMPTY', None),
    ]

    def test_matrix(self):
        prof = base_profile()
        for host, kind, env in self.MATRIX:
            with self.subTest(host=host):
                self.assertEqual(qp.classify_host(prof, host), (kind, env))

    def test_no_substring_rule_portability(self):
        prof = host_profile(production_hosts=['api.example.com'],
                            targets={'uat': {'hosts': ['uat-api.example.com']}})
        self.assertEqual(qp.validate(prof), [])
        self.assertEqual(qp.classify_host(prof, 'uat-api.example.com'), ('ENV', 'uat'))
        self.assertEqual(qp.classify_host(prof, 'v2.api.example.com'), ('PRODUCTION', None))

    def test_no_ignored_prefixes(self):
        prof = host_profile(ignored_host_prefixes=[])
        self.assertEqual(qp.classify_host(prof, 'cms.example.net'), ('UNKNOWN', None))
        prof['environments'].pop('ignored_host_prefixes')
        self.assertEqual(qp.classify_host(prof, 'cms.example.net'), ('UNKNOWN', None))

    def test_normalize(self):
        self.assertEqual(qp.normalize_host(' A.Example.NET:80 '), 'a.example.net')
        self.assertEqual(qp.normalize_host('a.example.net.'), 'a.example.net.')
        self.assertEqual(qp.normalize_host('[::1]:8080'), '[::1]')


def write(path, text):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def to_toml(d):
    """Tiny TOML writer for the test profile (strings, ints, bools, lists of scalars/tables)."""
    def val(v):
        if isinstance(v, bool):
            return 'true' if v else 'false'
        if isinstance(v, int):
            return str(v)
        if isinstance(v, str):
            return json.dumps(v)
        if isinstance(v, list):
            return '[' + ', '.join(val(x) for x in v) + ']'
        if isinstance(v, dict):
            return '{ ' + ', '.join(f'{k} = {val(x)}' for k, x in v.items()) + ' }'
        raise TypeError(v)
    out = []

    def table(prefix, t):
        scalars = {k: v for k, v in t.items() if not isinstance(v, dict)}
        if prefix:
            out.append(f'[{prefix}]')
        out.extend(f'{k} = {val(v)}' for k, v in scalars.items())
        for k, v in t.items():
            if isinstance(v, dict):
                table(f'{prefix}.{k}' if prefix else k, v)
    table('', d)
    return '\n'.join(out) + '\n'


class U13Discovery(unittest.TestCase):
    def test_single_app(self):
        with tempfile.TemporaryDirectory() as root:
            write(os.path.join(root, '.qa', 'project.toml'), to_toml(base_profile()))
            p = qp.load_profile(root=root)
            self.assertTrue(p['_path'].endswith('.qa/project.toml'))

    def test_monorepo_needs_app(self):
        with tempfile.TemporaryDirectory() as root:
            for app in ('one', 'two'):
                write(os.path.join(root, '.qa', app, 'project.toml'), to_toml(base_profile()))
            with self.assertRaises(qp.ProfileError) as e:
                qp.find_profile(root)
            self.assertIn('--app', str(e.exception))
            self.assertTrue(qp.find_profile(root, 'two').replace('\\', '/').endswith('.qa/two/project.toml'))
            with self.assertRaises(qp.ProfileError):
                qp.find_profile(root, 'three')

    def test_one_app_folder_is_used(self):
        with tempfile.TemporaryDirectory() as root:
            write(os.path.join(root, '.qa', 'only', 'project.toml'), to_toml(base_profile()))
            self.assertTrue(qp.find_profile(root).replace('\\', '/').endswith('.qa/only/project.toml'))

    def test_ambiguous_single_and_app(self):
        with tempfile.TemporaryDirectory() as root:
            write(os.path.join(root, '.qa', 'project.toml'), to_toml(base_profile()))
            write(os.path.join(root, '.qa', 'app', 'project.toml'), to_toml(base_profile()))
            with self.assertRaises(qp.ProfileError) as e:
                qp.find_profile(root)
            self.assertIn('ambiguous', str(e.exception))

    def test_not_found(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(qp.ProfileError) as e:
                qp.find_profile(root)
            self.assertIn('no project profile', str(e.exception))

    def test_toml_syntax_error_and_invalid_profile(self):
        with tempfile.TemporaryDirectory() as root:
            p = os.path.join(root, 'bad.toml')
            write(p, 'schema_version = \n')
            with self.assertRaises(qp.ProfileError) as e:
                qp.load_profile(p)
            self.assertIn('TOML syntax error', str(e.exception))
            d = base_profile()
            d['environments']['production_hosts'] = []
            write(p, to_toml(d))
            with self.assertRaises(qp.ProfileError):
                qp.load_profile(p)


class U14Cli(unittest.TestCase):
    def run_cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = qp.main(list(argv))
        return code, buf.getvalue()

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as root:
            good = os.path.join(root, 'good.toml')
            write(good, to_toml(base_profile()))
            d = base_profile()
            d['environments']['production_hosts'] = []
            bad = os.path.join(root, 'bad.toml')
            write(bad, to_toml(d))
            cases = [
                (('check', '--profile', good), 0, 'PROFILE OK'),
                (('check', '--profile', bad), 1, 'PROFILE INVALID'),
                (('check', '--root', root), 2, 'PROFILE NOT FOUND'),
                (('get', 'report.name_prefix', '--profile', good), 0, '"Example"'),
                (('get', 'report.missing', '--profile', good), 2, 'KEY NOT FOUND'),
                (('host', 'uat-api.example.net', '--profile', good), 0, 'ENV:uat'),
                (('host', 'cms.example.net', '--profile', good), 0, 'IGNORED'),
                (('host', 'API.EXAMPLE.COM.', '--profile', good), 4, 'PRODUCTION'),
                (('host', 'other.example.net', '--profile', good), 3, 'UNKNOWN'),
                (('host', 'uat-api.example.net', '--profile', bad), 1, 'PROFILE INVALID'),
            ]
            for argv, code, text in cases:
                with self.subTest(argv=argv):
                    got, out = self.run_cli(*argv)
                    self.assertEqual(got, code, out)
                    self.assertIn(text, out)


class U15SchemaFile(unittest.TestCase):
    SUPPORTED = {'type', 'required', 'properties', 'additionalProperties', 'propertyNames', 'enum', 'pattern',
                 'minItems', 'minLength', 'minProperties', 'items', 'description', 'title', '$schema', '$id',
                 'x-group', 'x-free-text', 'x-regex', 'x-account'}
    GROUPS = {'meta', 'execution', 'paths', 'capture', 'report'}

    def test_only_supported_keywords(self):
        def walk(node, where):
            for k, v in node.items():
                if where.endswith('.properties'):
                    walk(v, f'{where}.{k}')
                    continue
                self.assertIn(k, self.SUPPORTED, f'{where}: unsupported keyword {k}')
                if isinstance(v, dict) and k in ('properties', 'items', 'additionalProperties', 'propertyNames'):
                    walk(v, f'{where}.{k}')
        walk(qp.load_schema(), '$')

    def test_every_section_has_a_group_and_is_closed(self):
        schema = qp.load_schema()
        self.assertIs(schema['additionalProperties'], False)
        for name, node in schema['properties'].items():
            with self.subTest(section=name):
                self.assertIn(node.get('x-group'), self.GROUPS)
                if node.get('type') == 'object':
                    self.assertIs(node.get('additionalProperties'), False)

    def test_patterns_compile(self):
        import re
        def walk(node):
            if isinstance(node, dict):
                if isinstance(node.get('pattern'), str):
                    re.compile(node['pattern'])
                for v in node.values():
                    walk(v)
        walk(qp.load_schema())


if __name__ == '__main__':
    unittest.main()
