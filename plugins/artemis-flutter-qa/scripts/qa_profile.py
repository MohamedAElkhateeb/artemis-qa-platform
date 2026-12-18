"""Load, validate and query the flutter-qa project profile (.qa/[<app>/]project.toml).

Usage (from the project root):
  python -I -B -X utf8 <skill>/scripts/qa_profile.py check [--profile PATH | --app NAME] [--root DIR]
  python -I -B -X utf8 <skill>/scripts/qa_profile.py get <dotted.key> [--profile PATH | --app NAME]
  python -I -B -X utf8 <skill>/scripts/qa_profile.py host <hostname> [--profile PATH | --app NAME]

Exit codes:
  check: 0 valid | 1 invalid profile | 2 usage error or profile not found
  get:   0 found | 1 invalid profile | 2 usage error, profile or key not found
  host:  0 environment / ignored / empty | 3 unknown host (STOP) | 4 production host (STOP)
         1 invalid profile | 2 usage error or profile not found

The profile is fail-closed: a missing, ambiguous or invalid profile stops the caller. Validation
reports every problem at once. Standard library only; Python >= 3.11 (tomllib).
"""
import sys

if sys.version_info < (3, 11):
    sys.exit('ERROR: Python 3.11 or newer is required (tomllib).')

import argparse
import json
import os
import re
import tomllib

ANALYZER_VERSION = '1'
SCHEMA_VERSION = 1
SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'schemas', 'project.schema.json')

# D24 - secret patterns: same families and thresholds as the report secret scan, plus PEM and
# Authorization. Applied to every string value except x-regex fields.
SECRET_PATTERNS = {
    'JWT': r'eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}',
    'bearer token': r'(?i)bearer\s+[A-Za-z0-9._\-]{12,}',
    'token/key value': r'(?i)"?(access_?token|refresh_?token|token|api_?key|client_?secret|secret)"?\s*[:=]\s*"?[A-Za-z0-9._\-]{16,}',
    'password value': r'(?i)"?(password|passwd|pwd)"?\s*[:=]\s*"?[^\s",}<]{3,}',
    'authorization value': r'(?i)authorization\s*[:=]\s*\S{8,}',
    'private key': r'-----BEGIN [A-Z ]*PRIVATE KEY-----',
}
# D24 - personal data: free-text fields only. Plain numbers and IDs are never rejected.
_LABELS = ('phone|mobile|tel|whatsapp|national id|iqama|passport|'
           '\u062c\u0648\u0627\u0644|\u0647\u0627\u062a\u0641|\u0647\u0648\u064a\u0629|'
           '\u0625\u0642\u0627\u0645\u0629|\u062c\u0648\u0627\u0632')
PERSONAL_PATTERNS = {
    'email address': r'[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}',
    'international phone number': r'\+\d[\d\s-]{7,14}\d',
    'labelled personal number': r'(?i)(' + _LABELS + r')\D{0,20}\d{8,}',
}
# D24 - account.description holds a role only: any run of 8+ digits is rejected there.
ACCOUNT_PATTERNS = {'8 or more digits in the account description': r'\d{8,}'}


class ProfileError(Exception):
    def __init__(self, problems, path=None):
        self.problems, self.path = list(problems), path
        super().__init__('; '.join(self.problems))


# ---------------------------------------------------------------- host classification (D21, rule R)
def normalize_host(host):
    """trim + lowercase + drop the port. The trailing dot is kept (removed for the production check only)."""
    h = (host or '').strip().lower()
    if h.startswith('['):
        return h.split(']')[0] + ']'
    if h.count(':') == 1:
        h = h.rsplit(':', 1)[0]
    return h


def is_production(host, production_hosts):
    b = normalize_host(host).rstrip('.')
    return any(b == p or b.endswith('.' + p) for p in production_hosts)


def classify_host(profile, host):
    """Return (kind, environment). kind: PRODUCTION | IGNORED | ENV | UNKNOWN | EMPTY.
    Order: production, ignored, environment, unknown. UNKNOWN and PRODUCTION mean STOP."""
    env = profile['environments']
    prod = env['production_hosts']
    n = normalize_host(host)
    if not n:
        return 'EMPTY', None
    if is_production(n, prod):
        return 'PRODUCTION', None
    prefixes = tuple(env.get('ignored_host_prefixes', []))
    if prefixes and n.startswith(prefixes) and not any(p in n for p in prod):
        return 'IGNORED', None
    for name, target in env['targets'].items():
        if n in target['hosts']:
            return 'ENV', name
    return 'UNKNOWN', None


# ---------------------------------------------------------------- schema subset validator
def load_schema(path=SCHEMA_PATH):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


_TYPES = {'object': dict, 'array': list, 'string': str, 'boolean': bool}


def _type_ok(value, t):
    if t == 'integer':
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, _TYPES[t])


def _scan(value, where, node, problems):
    if node.get('x-regex'):
        try:
            re.compile(value)
        except re.error as e:
            problems.append(f'{where}: invalid regular expression ({e})')
        return
    for name, pat in SECRET_PATTERNS.items():
        if re.search(pat, value):
            problems.append(f'{where}: looks like a secret ({name}); keep secrets out of the profile')
    if node.get('x-free-text'):
        for name, pat in PERSONAL_PATTERNS.items():
            if re.search(pat, value):
                problems.append(f'{where}: looks like personal data ({name}); describe roles, not people')
    if node.get('x-account'):
        for name, pat in ACCOUNT_PATTERNS.items():
            if re.search(pat, value):
                problems.append(f'{where}: {name}; the account description holds the role only')


def _validate(value, node, where, problems):
    t = node.get('type')
    if t and not _type_ok(value, t):
        problems.append(f'{where}: expected {t}, got {type(value).__name__}')
        return
    if 'enum' in node and value not in node['enum']:
        problems.append(f'{where}: {value!r} is not one of {node["enum"]}')
    if isinstance(value, str):
        if len(value) < node.get('minLength', 0):
            problems.append(f'{where}: must not be empty')
        if 'pattern' in node and not re.search(node['pattern'], value):
            problems.append(f'{where}: {value!r} does not match {node["pattern"]}')
        _scan(value, where, node, problems)
    elif isinstance(value, list):
        if len(value) < node.get('minItems', 0):
            problems.append(f'{where}: needs at least {node["minItems"]} item(s)')
        for i, item in enumerate(value):
            _validate(item, node.get('items', {}), f'{where}[{i}]', problems)
    elif isinstance(value, dict):
        if len(value) < node.get('minProperties', 0):
            problems.append(f'{where}: needs at least {node["minProperties"]} entr(y/ies)')
        for key in node.get('required', []):
            if key not in value:
                problems.append(f'{where}.{key}: required key is missing' if where else f'{key}: required key is missing')
        props = node.get('properties', {})
        extra = node.get('additionalProperties', True)
        name_pat = node.get('propertyNames', {}).get('pattern')
        for key, sub in value.items():
            path = f'{where}.{key}' if where else key
            if name_pat and not re.search(name_pat, key):
                problems.append(f'{path}: name does not match {name_pat}')
            if key in props:
                _validate(sub, props[key], path, problems)
            elif extra is False:
                problems.append(f'{path}: unknown key (check the spelling against the schema in schemas/)')
            elif isinstance(extra, dict):
                _validate(sub, extra, path, problems)


def _relpath_problems(p, where):
    s = p.replace('\\', '/')
    if s.startswith('/') or re.match(r'^[A-Za-z]:', s):
        return [f'{where}: must be relative to the project root']
    if '..' in s.split('/'):
        return [f'{where}: must not contain ..']
    return []


FRAMEWORKS = {'flutter': ('Flutter', 'pretty_dio'), 'react_native': ('React Native', 'rn_http')}


def framework(profile):
    """'flutter' (default) or 'react_native'."""
    return (profile.get('project') or {}).get('framework') or 'flutter'


def app_owner(profile):
    """Owner name for app-side defects: 'Flutter' or 'React Native'."""
    return FRAMEWORKS[framework(profile)][0]


def _cross_checks(d, problems):
    fw = framework(d) if isinstance(d.get('project'), dict) else 'flutter'
    adapter = d.get('capture', {}).get('adapter') if isinstance(d.get('capture'), dict) else None
    if fw in FRAMEWORKS and adapter not in (None, 'none', FRAMEWORKS[fw][1]):
        problems.append(f'capture.adapter: {adapter!r} does not read a {FRAMEWORKS[fw][0]} app; use '
                        f'{FRAMEWORKS[fw][1]!r} or "none" (project.framework is {fw!r})')
    env = d.get('environments') if isinstance(d.get('environments'), dict) else {}
    targets = env.get('targets') if isinstance(env.get('targets'), dict) else {}
    prod = [p for p in env.get('production_hosts', []) if isinstance(p, str)]
    prefixes = tuple(p for p in env.get('ignored_host_prefixes', []) if isinstance(p, str))
    if isinstance(env.get('default'), str) and targets and env['default'] not in targets:
        problems.append(f'environments.default: {env["default"]!r} is not one of the targets {sorted(targets)}')
    seen = {}
    for name, t in targets.items():
        for h in (t.get('hosts', []) if isinstance(t, dict) else []):
            if not isinstance(h, str):
                continue
            where = f'environments.targets.{name}.hosts'
            if is_production(h, prod):
                problems.append(f'{where}: {h!r} is classified as production by production_hosts')
            if prefixes and h.startswith(prefixes) and not any(p in h for p in prod):
                problems.append(f'{where}: {h!r} starts with an ignored prefix and would never be tested')
            if h in seen:
                problems.append(f'{where}: {h!r} is also listed under {seen[h]!r}')
            seen[h] = name
    runs = d.get('runs', {}).get('dir') if isinstance(d.get('runs'), dict) else None
    if isinstance(runs, str):
        problems += _relpath_problems(runs, 'runs.dir')
        if runs.replace('\\', '/').strip('/').split('/')[0] == '.qa':
            problems.append('runs.dir: must not be inside the project package (.qa)')
    src = d.get('sources') if isinstance(d.get('sources'), dict) else {}
    for kind in ('docs', 'catalogs'):
        ids = set()
        for i, item in enumerate(src.get(kind, []) if isinstance(src.get(kind), list) else []):
            if not isinstance(item, dict):
                continue
            if isinstance(item.get('path'), str):
                problems += _relpath_problems(item['path'], f'sources.{kind}[{i}].path')
            if item.get('id') in ids:
                problems.append(f'sources.{kind}[{i}].id: duplicate id {item["id"]!r}')
            ids.add(item.get('id'))
    paths = set()
    nosend = d.get('safety', {}).get('no_send', []) if isinstance(d.get('safety'), dict) else []
    for i, item in enumerate(nosend if isinstance(nosend, list) else []):
        if isinstance(item, dict) and item.get('path') in paths:
            problems.append(f'safety.no_send[{i}].path: duplicate {item["path"]!r}')
        if isinstance(item, dict):
            paths.add(item.get('path'))


def validate(data, schema=None):
    """Return the list of problems (empty = valid)."""
    problems = []
    _validate(data, schema or load_schema(), '', problems)
    if isinstance(data, dict):
        _cross_checks(data, problems)
    return problems


# ---------------------------------------------------------------- discovery and loading
def find_profile(root='.', app=None):
    """Return the profile path. Never chooses silently between several apps."""
    qa = os.path.join(root, '.qa')
    single = os.path.join(qa, 'project.toml')
    apps = sorted(n for n in (os.listdir(qa) if os.path.isdir(qa) else [])
                  if os.path.isfile(os.path.join(qa, n, 'project.toml')))
    if app:
        p = os.path.join(qa, app, 'project.toml')
        if not os.path.isfile(p):
            raise ProfileError([f'no profile for app {app!r} at {p}'])
        return p
    if os.path.isfile(single) and apps:
        raise ProfileError([f'ambiguous: both {single} and app profiles {apps} exist; pass --app or --profile'])
    if os.path.isfile(single):
        return single
    if len(apps) == 1:
        return os.path.join(qa, apps[0], 'project.toml')
    if len(apps) > 1:
        raise ProfileError([f'several app profiles found {apps}; pass --app NAME (no app is chosen automatically)'])
    raise ProfileError([f'no project profile found under {qa} (expected .qa/project.toml or .qa/<app>/project.toml)'])


def load_profile(path=None, root='.', app=None):
    """Load and validate. Raises ProfileError (fail-closed) on any problem."""
    path = path or find_profile(root, app)
    if not os.path.isfile(path):
        raise ProfileError([f'profile not found: {path}'], path)
    try:
        with open(path, 'rb') as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ProfileError([f'TOML syntax error: {e}'], path)
    problems = validate(data)
    if problems:
        raise ProfileError(problems, path)
    data['_path'] = os.path.normpath(path).replace('\\', '/')
    return data


def get_key(profile, dotted):
    cur = profile
    for part in dotted.split('.'):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            raise KeyError(dotted)
    return cur


def add_profile_args(parser):
    parser.add_argument('--profile', help='path to project.toml (default: discovered under <root>/.qa)')
    parser.add_argument('--app', help='app folder under .qa/ in a monorepo')
    parser.add_argument('--root', default='.', help='project root (default: current directory)')


def profile_from_args(args):
    return load_profile(args.profile, args.root, args.app)


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description='flutter-qa project profile')
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('check', 'get', 'host'):
        sp = sub.add_parser(name)
        if name == 'get':
            sp.add_argument('key')
        if name == 'host':
            sp.add_argument('hostname')
        add_profile_args(sp)
    a = ap.parse_args(argv)
    try:
        prof = profile_from_args(a)
    except ProfileError as e:
        found = e.path is not None
        print(f'PROFILE INVALID: {e.path} - {len(e.problems)} problem(s)' if found else 'PROFILE NOT FOUND')
        for p in e.problems:
            print(f'  - {p}')
        return 1 if found else 2
    if a.cmd == 'check':
        envs = ', '.join(prof['environments']['targets'])
        print(f'PROFILE OK: {prof["_path"]} (schema {prof["schema_version"]}, app {prof["project"]["app_id"]}, environments {envs})')
        return 0
    if a.cmd == 'get':
        try:
            print(json.dumps(get_key(prof, a.key), ensure_ascii=False))
            return 0
        except KeyError:
            print(f'KEY NOT FOUND: {a.key}')
            return 2
    kind, env = classify_host(prof, a.hostname)
    print(f'ENV:{env}' if kind == 'ENV' else kind)
    return {'PRODUCTION': 4, 'UNKNOWN': 3}.get(kind, 0)


if __name__ == '__main__':
    sys.exit(main())
