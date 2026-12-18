"""Build the Backend Postman collection (v2.1) of failed requests for one run folder. Run from the repo root.

Usage: python -I -B -X utf8 <skill>/scripts/build_postman.py <run_dir> [out_dir] [collection_file_name] [other_run_dir] [--app NAME | --profile PATH]
  out_dir              default <run_dir>/Postman
  collection_file_name default <ENV>_Failed_Requests.postman_collection.json
  other_run_dir        optional; only fills the README column "Other run" (is the defect also recorded there)
Reads results.json, run_env.json and evidence/*/api.json. Writes only <out_dir>/<name> and <out_dir>/README.md.
Nothing is sent: no scripts, no events. Never run the generated requests as part of the QA run.
"""
import json, os, re, sys, glob, uuid
from urllib.parse import urlsplit, parse_qsl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qa_profile  # noqa: E402
import redact  # noqa: E402
_PA = {}
for _flag in ('--app', '--profile', '--root'):
    if _flag in sys.argv:
        _k = sys.argv.index(_flag)
        _PA[_flag[2:]] = sys.argv[_k + 1]
        del sys.argv[_k:_k + 2]

if len(sys.argv) < 2:
    sys.exit(__doc__)
try:
    PROFILE = qa_profile.load_profile(_PA.get('profile'), _PA.get('root', '.'), _PA.get('app'))
except qa_profile.ProfileError as _ex:
    sys.exit('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in _ex.problems))
DISPLAY = PROFILE['project']['display_name']
PRODS = ', '.join(PROFILE['environments']['production_hosts'])
PRODS_MD = ', '.join(f'`{p}`' for p in PROFILE['environments']['production_hosts'])
API_PREFIX = re.compile(r'^/api/v\d+/')  # shortened request names
RUN = sys.argv[1].rstrip('/\\').replace('\\', '/')
d = json.load(open(f'{RUN}/results.json', encoding='utf-8'))
env = json.load(open(f'{RUN}/run_env.json', encoding='utf-8'))
ENV = env['environment'].upper()
HOST = env['api_hosts'][0]
_KIND = qa_profile.classify_host(PROFILE, HOST)[0]  # rule R
if _KIND == 'PRODUCTION':
    sys.exit(f'STOP: {HOST} is production. No Postman collection is built for production.')
if _KIND != 'ENV':
    sys.exit(f'STOP: {HOST} is not an environment host in the profile ({_KIND}). No Postman collection is built.')
BASE = f'https://{HOST}'
OUT = sys.argv[2] if len(sys.argv) > 2 else f'{RUN}/Postman'
NAME = sys.argv[3] if len(sys.argv) > 3 else f'{ENV}_Failed_Requests.postman_collection.json'
OTHER = sys.argv[4].rstrip('/\\').replace('\\', '/') if len(sys.argv) > 4 else None
CAPS = {os.path.dirname(p).replace(os.sep, '/'): redact.redact_capture(json.load(open(p, encoding='utf-8')))
        for p in sorted(glob.glob(f'{RUN}/evidence/*/api.json'))}
defects = {x['id']: x for x in d.get('defects', [])}
scs = d['scenarios']
REDACT = re.compile(r'(?im)^(\s*(?:signature|challenge)\s*:\s*)(\S+)')
NO_SEND = {x['path']: x['message'] for x in PROFILE.get('safety', {}).get('no_send', [])}  # evidence-based side effects (profile safety.no_send); never remove an entry without its evidence
STATUS_TEXT = {200: 'OK', 400: 'Bad Request', 401: 'Unauthorized', 403: 'Forbidden', 404: 'Not Found', 500: 'Internal Server Error', 0: 'No response'}


def caps_of(s):
    return [os.path.dirname(p) for p in s.get('evidence', []) if p.endswith(('api.log', 'api.json'))]


def matches(s, c):
    pools = [f for f in dict.fromkeys(caps_of(s)) if f in CAPS] or list(CAPS)
    hits = [(f, i) for f in pools for i, x in enumerate(CAPS[f]['calls'])
            if x.get('path') == c.get('path') and x.get('method') == c.get('method')]
    same = [(f, i) for f, i in hits if CAPS[f]['calls'][i].get('status') == c.get('status')]
    hits = same or hits
    toks = [t for t in re.split(r'[\s,;]+', c.get('params') or '') if '=' in t]
    byp = [(f, i) for f, i in hits if toks and all(t in CAPS[f]['calls'][i]['url'] for t in toks)]
    return byp or hits


def backend_relevant(s):
    if s['status'] not in ('FAIL', 'BLOCKED', 'NEEDS MORE EVIDENCE'):
        return False
    owners = {defects[x]['owner'] for x in s.get('defect_ids') or [] if x in defects}
    return s.get('owner') in (None, 'Backend', 'Shared', 'Unknown') or bool(owners & {'Backend', 'Shared'})


items = {}   # (folder, idx) -> info
excluded = []
for s in scs:
    rel = backend_relevant(s)
    for c in s.get('api', []):
        if not rel:
            if s['status'] != 'PASS':
                excluded.append((s['id'], s['status'], f"{c['method']} {c['path']} -> {c.get('status')}",
                                 f"{s.get('owner')}-owned per the test result; no Backend / Shared defect linked" if s['status'] == 'FAIL'
                                 else 'Test-data / environment limitation (empty data), not a failure'))
            continue
        hs = matches(s, c)
        for f, i in hs:
            it = items.setdefault((f, i), {'tcs': [], 'cites': []})
            it['tcs'].append(s['id']); it['cites'].append((s, c))
        if len(hs) > 1:
            print(f'NOTE {s["id"]} {c["path"]}: {len(hs)} captured instances included')
# excluded lines whose call is in the collection anyway
inc = {(CAPS[f]['calls'][i]['method'], CAPS[f]['calls'][i]['path'], CAPS[f]['calls'][i].get('status')): info['tcs'] for (f, i), info in items.items()}
for n, (a, b, c, r) in enumerate(excluded):
    m, rest = c.split(' ', 1); pth, st = rest.split(' -> ')
    key = (m, pth, int(st) if st.isdigit() else st)
    if key in inc:
        excluded[n] = (a, b, c, r + f' — the same call is in the collection under {", ".join(dict.fromkeys(inc[key]))}')
# every non-2xx call on this run's host, even if no scenario cites it
for f, cap in CAPS.items():
    for i, x in enumerate(cap['calls']):
        st = x.get('status') or 0
        if st >= 400 or st == 0:
            if x.get('host') != HOST:
                excluded.append(('-', '-', f"{x['method']} {x.get('url')} -> {st or 'no response'}",
                                 f'Host {x.get("host")} is not this run\'s environment ({HOST}); captured before the environment switch (OBS-PRE-02), no response body'))
                continue
            items.setdefault((f, i), {'tcs': [], 'cites': []})


def describe(f, i, info):
    x = CAPS[f]['calls'][i]
    src = f'{f}/api.json call #{i + 1} (also {f}/api.log #{i + 1})'
    lines = [f'**Environment:** {ENV} — `{HOST}` (tenant {", ".join(env.get("tenant_ids", [])) or "-"})',
             f'**Source evidence:** `{src}`', f'**Captured status:** {x.get("status") or "no response"} · {x.get("ms")} ms · Accept-Language: {x.get("accept_language")}']
    if NO_SEND.get(x['path']):
        lines.insert(0, f'> ⚠️ {NO_SEND[x["path"]]}')
    seen = set()
    for s, c in info['cites']:
        if s['id'] in seen:
            continue
        seen.add(s['id'])
        dl = [defects[k] for k in s.get('defect_ids') or [] if k in defects]
        lines += [f'\n### {s["id"]} — {s.get("title")} ({s["status"]}, owner {s.get("owner") or "not decided"})',
                  f'**Expected (from the rule {", ".join(s.get("refs", []))}):** {s.get("expected")}',
                  f'**Actual:** {s.get("actual")}']
        for dd in dl:
            lines.append(f'**{dd["id"]}** ({dd.get("owner")}, {dd.get("severity")}): {dd.get("title")}')
        if s.get('triage_reason'):
            lines.append(f'**Why this owner:** {s["triage_reason"]}')
        if c.get('evidence_excerpt'):
            lines.append(f'**Key part of the response:** `{c["evidence_excerpt"]}`')
    if not info['cites']:
        lines.append('\nNot cited by a test case: a failed call captured during the run (pre-run / sign-in). Listed because the status is an error.')
    lines.append('\n**Notes:** the body texts are as printed by the app logger (PrettyDioLogger) — content unchanged, some JSON commas missing. '
                 'Authorization is never logged by the capture: enable the Authorization header and set `{{accessToken}}` yourself if the endpoint needs it.')
    return '\n'.join(lines)


def build_item(f, i, info):
    x = CAPS[f]['calls'][i]
    u = urlsplit(x['url'])
    q = [{'key': k, 'value': v} for k, v in parse_qsl(u.query, keep_blank_values=True)]
    raw = '{{baseUrl}}' + u.path + (f'?{u.query}' if u.query else '')
    hdr = [{'key': k, 'value': str(v), 'type': 'text'} for k, v in (x.get('headers') or {}).items()]
    hdr.append({'key': 'Authorization', 'value': 'Bearer {{accessToken}}', 'type': 'text', 'disabled': True,
                'description': 'Not in the capture (the logger never prints it). Enable only on a test environment with your own token.'})
    req = {'method': x['method'], 'header': hdr,
           'url': {'raw': raw, 'host': ['{{baseUrl}}'], 'path': [p for p in u.path.split('/') if p], **({'query': q} if q else {})}}
    body_note = ''
    if x.get('request_body'):
        b, n = REDACT.subn(r'\1<redacted>', x['request_body'])
        body_note = ' Request body as printed by the logger (map format, not JSON)' + (f'; {n} authentication value(s) redacted' if n else '') + '.'
        req['body'] = {'mode': 'raw', 'raw': b, 'options': {'raw': {'language': 'text'}}}
    elif x['method'] != 'GET':
        body_note = ' Original request payload unavailable in the capture — not reconstructed.'
    desc = describe(f, i, info) + body_note
    req['description'] = desc
    st = x.get('status') or 0
    resp = {'name': f'Captured response ({st or "no response"}) — {", ".join(dict.fromkeys(info["tcs"])) or "pre-run"}',
            'originalRequest': {k: v for k, v in req.items() if k != 'description'}, 'status': STATUS_TEXT.get(st, str(st)), 'code': st,
            '_postman_previewlanguage': 'text', 'header': [],
            'body': x.get('response_body') if x.get('response_body') else '(no response body captured)'}
    tcs = ', '.join(dict.fromkeys(info['tcs']))
    name = f'{x["method"]} {API_PREFIX.sub("", u.path)} → {st or "no response"}  ({f.split("/evidence/")[1]} #{i + 1})'
    return {'name': name, 'request': req, 'response': [resp]}


folders = {}
order = {s['id']: n for n, s in enumerate(scs)}
for (f, i), info in sorted(items.items(), key=lambda kv: (min([order.get(t, 999) for t in kv[1]['tcs']] or [999]), kv[0])):
    key = info['tcs'][0] if info['tcs'] else 'Pre-run (not a test failure)'
    s = next((s for s in scs if s['id'] == key), None)
    fname = f'{key} — {s["title"]}' if s else key
    folders.setdefault(fname, {'name': fname, 'item': [],
                               'description': (f'{s["status"]} · owner {s.get("owner") or "not decided"} · defects {", ".join(s.get("defect_ids") or []) or "-"}' if s else
                                               'Failed calls captured outside the test cases (sign-in during the pre-run checks).')})['item'].append(build_item(f, i, info))

coll = {'info': {'_postman_id': str(uuid.uuid5(uuid.NAMESPACE_URL, RUN + NAME)), 'name': f'{DISPLAY} QA — {ENV} failed requests ({os.path.basename(RUN)})',
                 'schema': 'https://schema.getpostman.com/json/collection/v2.1.0/collection.json',
                 'description': (f'Requests from the {DISPLAY} QA run `{RUN}` ({ENV}, `{BASE}`) that failed or returned data that made a test case fail or block. '
                                 'For Backend inspection only. Do NOT run this collection with the Collection Runner; some GETs change data (see each request). '
                                 f'Never point it at production ({PRODS}). No scripts are included.')},
        'item': list(folders.values()),
        'variable': [{'key': 'baseUrl', 'value': BASE, 'type': 'string'},
                     {'key': 'accessToken', 'value': '', 'type': 'string', 'description': 'Set your own test token locally. Never commit it.'}]}
os.makedirs(OUT, exist_ok=True)
json.dump(coll, open(os.path.join(OUT, NAME), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

# ---------------- README
other_def = {x['id']: x for x in json.load(open(f'{OTHER}/results.json', encoding='utf-8')).get('defects', [])} if OTHER else None
rows = []
for fo in folders.values():
    for it in fo['item']:
        rows.append(f'| {fo["name"].split(" — ")[0]} | `{it["request"]["method"]} {it["request"]["url"]["raw"]}` | {it["response"][0]["code"] or "no response"} | `{it["name"].rsplit("(", 1)[1].rstrip(")")}` |')
def_rows = []
for did in sorted({k for fo in items.values() for s, c in fo['cites'] for k in (s.get('defect_ids') or []) if k in defects and defects[k]['owner'] in ('Backend', 'Shared')}):
    o = other_def.get(did) if other_def is not None else None
    def_rows.append(f'| {did} | {defects[did]["title"]} | {", ".join(defects[did]["scenarios"])} | '
                    + ('no other run given' if other_def is None else
                       f'also recorded in the other run ({", ".join(o["scenarios"])})' if o else 'not recorded in the other run') + ' |')
readme = f"""# {DISPLAY} QA — {ENV} failed requests (Postman)

**Run:** `{RUN}` · **Environment:** {ENV} · **Base URL:** `{BASE}` · **Tenant:** {", ".join(env.get("tenant_ids", [])) or "-"}
**Collection:** `{NAME}` (Postman Collection v2.1) · **Requests:** {sum(len(f['item']) for f in folders.values())} in {len(folders)} folders

## What is inside
Every request in this collection was taken, unchanged, from the run's redacted API captures (`evidence/*/api.json`):
- every call that returned an HTTP error or no response on `{HOST}`;
- every call cited by a FAIL / BLOCKED / NEEDS MORE EVIDENCE test case whose owner is Backend, Shared or not decided, or that is linked to a Backend / Shared defect, including HTTP 200 responses with missing or wrong business data.

Each request has: the exact method, path and query; the captured headers; the captured body (if any); the captured response as an example; the test case IDs; expected vs actual; the defect and why it is owned by Backend. Folders are named by test case.

| Folder | Request | Captured status | Source (evidence/…/api.json call #) |
|---|---|---|---|
{chr(10).join(rows)}

## Backend / Shared defects covered
| Defect | Problem | Test cases | Other run |
|---|---|---|---|
{chr(10).join(def_rows) or '| - | - | - | - |'}

## How to review safely
1. **Do not run the collection** (no Collection Runner, no monitors). There are no scripts in it.
2. Some GET endpoints change data. Requests marked **DO NOT SEND** in their description changed server state during the run.
3. Use only a test environment. Never point `{{{{baseUrl}}}}` at production ({PRODS_MD}).
4. The Authorization header is never in the capture. It is included **disabled** as `Bearer {{{{accessToken}}}}`; set your own test token locally if you need to send a request. Never save a real token in this file.
5. Bodies are as the app logger printed them (PrettyDioLogger): the content is complete, but some JSON commas are missing, and request bodies are in `key: value` form. Nothing was reconstructed.
6. Secrets were removed by the capture (tokens, Authorization, firebaseDeviceId, passwords). Biometric `challenge` / `signature` values are shown as `<redacted>`.

## Not included (and why)
| Test case | Status | Call | Reason |
|---|---|---|---|
{chr(10).join(f'| {a} | {b} | `{c}` | {r} |' for a, b, c, r in excluded) or '| - | - | - | - |'}

Full evidence (screenshots, all calls) is in the run's final QA report in `{RUN}/`.
"""
open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8').write(readme)
print(f'{OUT}/{NAME}: {sum(len(f["item"]) for f in folders.values())} requests, {len(folders)} folders; excluded {len(excluded)}')
