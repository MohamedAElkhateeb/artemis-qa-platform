#!/usr/bin/env python3
"""Project discovery (stage 2-3, 5): a compact, read-only inventory of a Flutter or React Native project.

Usage (from anywhere):
  python -I -B -X utf8 <skill>/scripts/discover_project.py [--root DIR] [--out inventory.json] [--md inventory.md]

Reads only: pubspec.yaml / package.json / app.json files, .fvmrc / .fvm/fvm_config.json,
android/app/build.gradle(.kts), Dart sources under lib/ and JS/TS sources of a React Native app (string literals
only), Markdown files, .env files (KEY NAMES ONLY - values are never read out or printed), and existing .qa
profiles. Writes only the --out / --md files it is given.

What it reports, for each app (Flutter: a pubspec.yaml with lib/main.dart; React Native: a package.json that
depends on react-native, with an android/ folder or an Expo app.json):
  framework, name, version, SDK constraint or React Native version, Flutter version (fvm), application id,
  flavors, HTTP libraries and capture adapter candidate,
  candidate backend hosts (from URL literals, commented lines marked), route-like and endpoint-like
  literals (counts and a short sample).
And for the project: Markdown documents (size, headings, ID-like tokens), existing test-case catalog
candidates, .env key names (device pins flagged), existing .qa profiles, and the focused question that
the user must answer (which hosts are test environments and which are production). Nothing is
classified as production or as an environment here: hosts are candidates only.
"""
import argparse
import json
import os
import re
import sys
from collections import Counter

ANALYZER_VERSION = '1'
SKIP_DIRS = {'.git', '.dart_tool', 'build', '.gradle', 'Pods', '.pub-cache', 'node_modules', '.idea', '.vscode',
             '.fvm', '.symlinks', 'ephemeral', '__pycache__', '.venv', '.claude', 'evidence', '_backups', '_staging'}
RUN_DIR = re.compile(r'^run-\d{4}-\d{2}-\d{2}')   # QA run folders hold evidence, not project sources
MAX_BYTES = 1_000_000
DART_STR = re.compile(r"""(?:r?'((?:[^'\\\n]|\\.)*)'|r?"((?:[^"\\\n]|\\.)*)")""")
URL_RE = re.compile(r'^https?://([^/\s\'"$]+)')
ROUTE_RE = re.compile(r'^/[a-z][A-Za-z0-9_/-]*$')
ENDPOINT_RE = re.compile(r'^/?(?:api/v\d+/)?[A-Za-z][\w-]*(?:/[A-Za-z$][\w${}.-]*)+')
CALL_HINT = re.compile(r'\burl\b|Url\b|endpoint|EndPoint|\.(get|post|put|patch|delete)\(|request\(', re.I)
ID_TOKEN = re.compile(r'\b[A-Z][A-Z0-9]{1,7}-(?:[A-Z]{1,6}-)?\d{1,4}\b')
TC_TOKEN = re.compile(r'\b[A-Z][A-Z0-9]{0,7}-TC-\d{1,4}\b|\bTC-[A-Z0-9]{1,8}-\d{1,4}\b')
PIN_KEYS = ('ARTEMIS_DEVICE_ID', 'ADB_DEVICE_SERIAL', 'ANDROID_SERIAL')
LOGGERS = {'pretty_dio_logger': 'pretty_dio'}
JS_EXTS = ('.js', '.jsx', '.ts', '.tsx')
JS_SKIP = {'android', 'ios', '__tests__', '__mocks__', 'e2e', 'coverage', 'dist', 'web-build', '.expo'}
JS_STR = re.compile(r"""'((?:[^'\\\n]|\\.)*)'|"((?:[^"\\\n]|\\.)*)"|`([^`$\\]*)`""")
SCREEN_RE = re.compile(r"""<[\w.]*Screen\b[^>]*?\bname=\{?["']([A-Za-z][\w-]*)["']""")
JS_HTTP = ('axios', 'ky', 'apisauce', 'superagent', '@apollo/client', 'urql', 'graphql-request', '@tanstack/react-query')


def walk(root, exts=None, names=None):
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS and not RUN_DIR.match(d))
        for fn in sorted(fns):
            if (exts and fn.endswith(exts)) or (names and fn in names):
                yield os.path.join(dp, fn)


def rel(path, root):
    return os.path.relpath(path, root).replace('\\', '/')


def read(path):
    if os.path.getsize(path) > MAX_BYTES:
        return None
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


def pubspec(text):
    out, section, dep = {'dependencies': [], 'path_deps': []}, None, None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        m = re.match(r'^([A-Za-z_]+):\s*(.*)$', line)
        if m:
            key, val = m.group(1), m.group(2).strip()
            section = key
            if key in ('name', 'version'):
                out[key] = val.strip('"\'')
            continue
        m = re.match(r'^  ([A-Za-z_][\w]*):\s*(.*)$', line)
        if m and section == 'environment' and m.group(1) == 'sdk':
            out['sdk'] = m.group(2).strip('"\'')
        elif m and section in ('dependencies', 'dev_dependencies'):
            out['dependencies'].append(m.group(1))
            dep = m.group(1)
        pm = re.match(r'^    path:\s*(\S+)\s*$', line)
        if pm and section == 'dependencies' and dep:
            out['path_deps'].append(pm.group(1).strip('"' + "'"))
    return out


def flutter_version(app_dir):
    for p in (os.path.join(app_dir, '.fvmrc'), os.path.join(app_dir, '.fvm', 'fvm_config.json')):
        if os.path.isfile(p):
            try:
                with open(p, encoding='utf-8') as f:
                    d = json.load(f)
                return d.get('flutter') or d.get('flutterSdkVersion')
            except (ValueError, OSError):
                return 'unreadable'
    return None


def android(app_dir):
    for name in ('build.gradle', 'build.gradle.kts'):
        p = os.path.join(app_dir, 'android', 'app', name)
        if os.path.isfile(p):
            t = read(p) or ''
            app_id = re.search(r'applicationId\s*=?\s*["\']([\w.]+)["\']', t)
            flavors = []
            m = re.search(r'productFlavors\s*\{', t)
            if m:
                depth, i, body = 1, m.end(), []
                while i < len(t) and depth:
                    depth += {'{': 1, '}': -1}.get(t[i], 0)
                    body.append(t[i])
                    i += 1
                flavors = re.findall(r'^\s*(?:create\(\s*["\'])?([A-Za-z]\w*)["\']?\)?\s*\{', ''.join(body), re.M)
            return {'file': name, 'application_id': app_id.group(1) if app_id else None, 'flavors': flavors}
    return {'file': None, 'application_id': None, 'flavors': []}


def dart_literals(app_dir, root):
    hosts, routes, endpoints = {}, Counter(), Counter()
    lib = os.path.join(app_dir, 'lib')
    for p in walk(lib, exts=('.dart',)):
        if p.endswith(('.g.dart', '.freezed.dart')):
            continue
        t = read(p)
        if t is None:
            continue
        r = rel(p, root)
        route_file = 'route' in os.path.basename(p).lower()
        for n, line in enumerate(t.splitlines(), 1):
            commented = line.lstrip().startswith('//')
            for m in DART_STR.finditer(line):
                s = m.group(1) if m.group(1) is not None else (m.group(2) or '')
                u = URL_RE.match(s)
                if u:
                    h = hosts.setdefault(u.group(1).lower(), {'host': u.group(1).lower(), 'refs': 0, 'commented_refs': 0, 'files': []})
                    h['commented_refs' if commented else 'refs'] += 1
                    if r not in h['files'] and len(h['files']) < 5:
                        h['files'].append(r)
                    continue
                if commented:
                    continue
                if route_file and ROUTE_RE.match(s):
                    routes[s] += 1
                elif CALL_HINT.search(line) and ENDPOINT_RE.match(s) and not s.startswith(('package:', 'dart:')):
                    endpoints[s.split('?')[0].lstrip('/')] += 1
    return sorted(hosts.values(), key=lambda h: (-h['refs'], h['host'])), routes, endpoints


def js_files(app_dir):
    for dp, dns, fns in os.walk(app_dir):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS and d not in JS_SKIP and not d.startswith('.')
                        and not RUN_DIR.match(d))
        for fn in sorted(fns):
            if fn.endswith(JS_EXTS) and not fn.endswith(('.d.ts', '.test.js', '.test.ts', '.test.tsx', '.spec.ts', '.config.js')):
                yield os.path.join(dp, fn)


def js_literals(app_dir, root):
    """Hosts, screen names and endpoint-like literals from a React Native app's JS/TS sources."""
    hosts, screens, endpoints = {}, Counter(), Counter()
    for p in js_files(app_dir):
        t = read(p)
        if t is None:
            continue
        r = rel(p, root)
        screens.update(SCREEN_RE.findall(t))
        for line in t.splitlines():
            commented = line.lstrip().startswith(('//', '*', '/*'))
            for m in JS_STR.finditer(line):
                s = next((g for g in m.groups() if g is not None), '')
                u = URL_RE.match(s)
                if u:
                    h = hosts.setdefault(u.group(1).lower(), {'host': u.group(1).lower(), 'refs': 0, 'commented_refs': 0, 'files': []})
                    h['commented_refs' if commented else 'refs'] += 1
                    if r not in h['files'] and len(h['files']) < 5:
                        h['files'].append(r)
                elif not commented and CALL_HINT.search(line) and ENDPOINT_RE.match(s) and not s.startswith(('./', '../', '@')):
                    endpoints[s.split('?')[0].lstrip('/')] += 1
    return sorted(hosts.values(), key=lambda h: (-h['refs'], h['host'])), screens, endpoints


def read_package_json(d):
    try:
        with open(os.path.join(d, 'package.json'), encoding='utf-8-sig') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def is_react_native_app(d):
    pkg = read_package_json(d)
    if not pkg:
        return False
    deps = {**(pkg.get('devDependencies') or {}), **(pkg.get('dependencies') or {})}
    return 'react-native' in deps and (os.path.isdir(os.path.join(d, 'android')) or os.path.isfile(os.path.join(d, 'app.json')))


def expo_android(app_dir):
    try:
        with open(os.path.join(app_dir, 'app.json'), encoding='utf-8-sig') as f:
            expo = (json.load(f) or {}).get('expo') or {}
    except (OSError, ValueError, AttributeError):
        return None
    return (expo.get('android') or {}).get('package') if isinstance(expo, dict) else None


def rn_app_info(app_dir, root):
    pkg = read_package_json(app_dir) or {}
    deps = {**(pkg.get('devDependencies') or {}), **(pkg.get('dependencies') or {})}
    hosts, screens, endpoints = js_literals(app_dir, root)
    an = android(app_dir)
    if not an['application_id']:
        an = {**an, 'application_id': expo_android(app_dir), 'file': an['file'] or ('app.json' if expo_android(app_dir) else None)}
    return {'path': rel(app_dir, root) or '.', 'framework': 'react_native', 'name': pkg.get('name'), 'version': pkg.get('version'),
            'sdk': None, 'react_native_version': deps.get('react-native'), 'expo_version': deps.get('expo'),
            'via_local_packages': [], 'flutter_version': None, 'android': an,
            'http_libraries': ['fetch (built in)'] + [d for d in JS_HTTP if d in deps],
            'capture_adapter_candidate': 'rn_http',
            'capture_setup': 'add react-native/artemisHttpLogger.js to the debug build (react-native/README.md)',
            'candidate_hosts': hosts,
            'routes': {'count': len(screens), 'sample': sorted(screens)[:15]},
            'endpoints': {'count': len(endpoints), 'sample': sorted(endpoints)[:20]}}


def read_pubspec(d):
    with open(os.path.join(d, 'pubspec.yaml'), encoding='utf-8-sig', errors='replace') as f:
        return pubspec(f.read())


def app_info(app_dir, root):
    ps = read_pubspec(app_dir)
    hosts, routes, endpoints = dart_literals(app_dir, root)
    deps = list(ps.get('dependencies', []))
    via = []
    for dep_path in ps.get('path_deps', []):   # local packages, one level (e.g. a shared core package)
        pkg = os.path.normpath(os.path.join(app_dir, dep_path))
        if not os.path.isfile(os.path.join(pkg, 'pubspec.yaml')) or not os.path.isdir(os.path.join(pkg, 'lib')):
            continue
        via.append(rel(pkg, root))
        deps += read_pubspec(pkg).get('dependencies', [])
        h2, r2, e2 = dart_literals(pkg, root)
        known = {h['host']: h for h in hosts}
        for h in h2:
            if h['host'] in known:
                k = known[h['host']]
                k['refs'] += h['refs']
                k['commented_refs'] += h['commented_refs']
                k['files'] = (k['files'] + [f for f in h['files'] if f not in k['files']])[:5]
            else:
                hosts.append(h)
        routes.update(r2)
        endpoints.update(e2)
    hosts.sort(key=lambda h: (-h['refs'], h['host']))
    return {'path': rel(app_dir, root) or '.', 'framework': 'flutter', 'name': ps.get('name'), 'version': ps.get('version'), 'sdk': ps.get('sdk'),
            'via_local_packages': via,
            'flutter_version': flutter_version(app_dir) or flutter_version(root), 'android': android(app_dir),
            'http_libraries': [d for d in deps if d in ('dio', 'http', 'chopper', 'retrofit')],
            'capture_adapter_candidate': next((LOGGERS[d] for d in deps if d in LOGGERS), 'none'),
            'candidate_hosts': hosts,
            'routes': {'count': len(routes), 'sample': sorted(routes)[:15]},
            'endpoints': {'count': len(endpoints), 'sample': sorted(endpoints)[:20]}}


def env_keys(path):
    keys = []
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            s = line.strip()
            if s and not s.startswith('#') and '=' in s:
                keys.append(s.split('=', 1)[0].strip().removeprefix('export ').strip())
    return keys


def discover(root):
    root = os.path.abspath(root)
    apps, packages = [], []
    for p in walk(root, names={'pubspec.yaml'}):
        d = os.path.dirname(p)
        (apps if os.path.isfile(os.path.join(d, 'lib', 'main.dart')) else packages).append(d)
    rn_apps = [os.path.dirname(p) for p in walk(root, names={'package.json'}) if is_react_native_app(os.path.dirname(p))]
    docs, catalogs = [], []
    for p in walk(root, exts=('.md',)):
        r = rel(p, root)
        t = read(p)
        if t is None:
            continue
        ids = Counter(m.group(0).rsplit('-', 1)[0] for m in ID_TOKEN.finditer(t))
        tcs = sorted(set(TC_TOKEN.findall(t)))
        entry = {'path': r, 'bytes': os.path.getsize(p), 'headings': len(re.findall(r'^#{1,6} ', t, re.M)),
                 'id_prefixes': dict(ids.most_common(8))}
        docs.append(entry)
        if len(tcs) >= 3:
            catalogs.append({'path': r, 'test_case_ids': len(tcs), 'first': tcs[0], 'last': tcs[-1]})
    envs = []
    for p in walk(root, names={'.env', '.env.local', '.env.uat', '.env.prod', '.env.dev'}):
        keys = env_keys(p)
        envs.append({'path': rel(p, root), 'keys': keys, 'device_pin_keys': [k for k in PIN_KEYS if k in keys]})
    qa = os.path.join(root, '.qa')
    profiles = sorted(rel(p, root) for p in walk(qa, names={'project.toml'})) if os.path.isdir(qa) else []
    app_list = [app_info(a, root) for a in apps] + [rn_app_info(a, root) for a in rn_apps]
    all_hosts = sorted({h['host'] for a in app_list for h in a['candidate_hosts']})
    question = ('Which of these backend hosts are test environments (and their names, e.g. uat), which are '
                'production, and which can be ignored (e.g. a CMS)? Hosts found: ' + (', '.join(all_hosts) or 'none')
                + '. Nothing is assumed: an unanswered host is treated as unknown (STOP).')
    warnings = [f'{e["path"]} names {", ".join(e["device_pin_keys"])} (values not read): it can pin ARTEMIS to a device.'
                for e in envs if e['device_pin_keys']]
    if len(app_list) > 1:
        warnings.append(f'{len(app_list)} apps found: the profile goes to .qa/<app>/project.toml and every command needs --app.')
    return {'analyzer_version': ANALYZER_VERSION, 'apps': app_list,
            'packages': sorted(rel(p, root) for p in packages), 'docs': docs, 'catalog_candidates': catalogs,
            'env_files': envs, 'qa_profiles': profiles, 'warnings': warnings, 'question_for_user': question}


def to_md(inv):
    out = ['# Project inventory', '', f'Analyzer version {inv["analyzer_version"]}. Read-only discovery; hosts are candidates only.', '']
    for a in inv['apps']:
        an = a['android']
        if a.get('framework') == 'react_native':
            line = (f'- React Native app `{a["name"]}`, version `{a["version"]}`, react-native `{a["react_native_version"]}`'
                    + (f', Expo `{a["expo_version"]}`' if a.get('expo_version') else ''))
        else:
            line = f'- name `{a["name"]}`, version `{a["version"]}`, SDK `{a["sdk"]}`, Flutter `{a["flutter_version"] or "not pinned"}`'
        out += [f'## App `{a["path"]}`', '', line,
                f'- application id `{an["application_id"]}`, flavors {", ".join(an["flavors"]) or "none"}',
                f'- HTTP libraries {", ".join(a["http_libraries"]) or "none"}; capture adapter candidate `{a["capture_adapter_candidate"]}`'
                + (f' ({a["capture_setup"]})' if a.get('capture_setup') else ''),
                f'- {"screens" if a.get("framework") == "react_native" else "routes"} {a["routes"]["count"]}, endpoint literals {a["endpoints"]["count"]}'
                + (f' (including local packages: {", ".join(a["via_local_packages"])})' if a['via_local_packages'] else ''), '',
                '| Candidate host | Refs | Commented-out refs | Files |', '|---|---|---|---|']
        out += [f'| `{h["host"]}` | {h["refs"]} | {h["commented_refs"]} | {", ".join(h["files"])} |' for h in a['candidate_hosts']] or ['| - | - | - | - |']
        out.append('')
    out += ['## Documents', '', '| Path | Bytes | Headings | ID prefixes |', '|---|---|---|---|']
    out += [f'| `{d["path"]}` | {d["bytes"]} | {d["headings"]} | {", ".join(f"{k} ({v})" for k, v in d["id_prefixes"].items()) or "-"} |' for d in inv['docs']]
    out += ['', '## Existing catalog candidates', '']
    out += [f'- `{c["path"]}`: {c["test_case_ids"]} IDs ({c["first"]} .. {c["last"]})' for c in inv['catalog_candidates']] or ['- none']
    out += ['', '## Environment files (key names only)', '']
    out += [f'- `{e["path"]}`: {", ".join(e["keys"]) or "no keys"}' for e in inv['env_files']] or ['- none']
    out += ['', '## Warnings', ''] + ([f'- {w}' for w in inv['warnings']] or ['- none'])
    out += ['', '## Question for the user (one, focused)', '', inv['question_for_user'], '']
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Read-only project discovery')
    ap.add_argument('--root', default='.')
    ap.add_argument('--out')
    ap.add_argument('--md')
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    inv = discover(a.root)
    for path, text in ((a.out, json.dumps(inv, indent=1, ensure_ascii=False)), (a.md, to_md(inv))):
        if path:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text + '\n')
    print(f'apps {len(inv["apps"])}, packages {len(inv["packages"])}, docs {len(inv["docs"])}, '
          f'catalog candidates {len(inv["catalog_candidates"])}, env files {len(inv["env_files"])}, profiles {len(inv["qa_profiles"])}')
    for w in inv['warnings']:
        print(f'WARNING: {w}')
    print(f'QUESTION: {inv["question_for_user"]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
