"""Simplified final QA report (Backend-facing). One run folder per call. Run from the repo root.

  python -I -B -X utf8 <skill>/scripts/build_final_report.py <run_dir> [out_html] [--captions FILE] [--map] [--app NAME | --profile PATH]

  out_html   default: <run_dir>/<report.name_prefix>_Final_QA_Report_<ENV>_<YYYY-MM-DD>.html (date from the run folder name)
  --captions optional {evidence path: caption} for screenshots with no evidence_meta entry; such captions are
             marked "caption written for this report". Prefer writing evidence_meta in results.json instead.
  --map      print which test case / check owns each screenshot and API call, write nothing.

Structure (agreed, keep it): Summary -> Test case cards (screenshots, full API request/response, result,
classification) -> Pre-run checks -> Server-side changes -> Observations / open questions / suggested extra
scenarios -> Limitations + report notes. There is no environment-comparison section and no defect list.

Every screenshot and every captured API call is shown ONCE, under its primary owner:
  - a screenshot / call cited by several test cases goes to the test case whose evidence folder it
    lives in, otherwise to the first test case (in results.json order) that cites it; the other test
    cases get a one-line plain-text note "shown under TC-x";
  - evidence no test case cites goes to its pre-run check / observation / server-side change.
Calls not cited by a test case and not named by a check or observation are not reproduced; they stay
in the original api.log / api.json files (stated as a report limitation).
Reads only the run folder. Writes only <out_html> (+ <out_html>.check.json). Exit 1 = a check failed.
"""
import base64, glob, hashlib, html, importlib.util, json, mimetypes, os, re, sys
from collections import Counter, OrderedDict
from urllib.parse import parse_qsl, urlsplit

argv = sys.argv[1:]
MAP = '--map' in argv
CAPTIONS = {}
if '--captions' in argv:
    k = argv.index('--captions')
    CAPTIONS = json.load(open(argv[k + 1], encoding='utf-8'))
    del argv[k:k + 2]
PROFILE_ARGS = {}
for _flag in ('--app', '--profile', '--root'):
    if _flag in argv:
        _k = argv.index(_flag)
        PROFILE_ARGS[_flag[2:]] = argv[_k + 1]
        del argv[_k:_k + 2]
args = [a for a in argv if a != '--map']
if not args:
    sys.exit(__doc__)
RUN = args[0].rstrip('/\\').replace('\\', '/')
spec = importlib.util.spec_from_file_location('rr', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'render_report.py'))
RR = importlib.util.module_from_spec(spec); spec.loader.exec_module(RR)
RR.BASE_DIRS[:] = [os.getcwd(), os.path.abspath(RUN), os.path.dirname(os.path.abspath(RUN))]
e, norm = RR.e, RR.norm
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qa_profile  # noqa: E402
import redact  # noqa: E402
try:
    PROFILE = qa_profile.load_profile(PROFILE_ARGS.get('profile'), PROFILE_ARGS.get('root', '.'), PROFILE_ARGS.get('app'))
except qa_profile.ProfileError as _ex:
    sys.exit('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in _ex.problems))
API_PREFIX = re.compile(r'^/api/v\d+/')  # shortened request names in the --map listing

data = json.load(open(f'{RUN}/results.json', encoding='utf-8'))
run_env = json.load(open(f'{RUN}/run_env.json', encoding='utf-8'))
ENV = run_env['environment'].upper()
_date = re.search(r'\d{4}-\d{2}-\d{2}', os.path.basename(RUN))
OUT = args[1] if len(args) > 1 else f'{RUN}/{PROFILE["report"]["name_prefix"]}_Final_QA_Report_{ENV}_{_date.group(0) if _date else "undated"}.html'
run = data['run']
scs = data['scenarios']
meta = {norm(k): v for k, v in data.get('evidence_meta', {}).items()}
defects = {d['id']: d for d in data.get('defects', [])}
FILES = sorted(norm(p) for p in glob.glob(f'{RUN}/evidence/**/*', recursive=True) if os.path.isfile(p))
IMGS = [f for f in FILES if RR.is_img(f)]
TXTS = [f for f in FILES if f.endswith('.txt')]
CAPS = OrderedDict((os.path.dirname(f), redact.redact_capture(json.load(open(f, encoding='utf-8')))) for f in FILES if f.endswith('/api.json'))
REDACT = re.compile(r'(?im)^(\s*(?:signature|challenge)\s*:\s*)(\S+)')
redactions = []
folder_of = lambda p: norm(p).split('/evidence/')[1].split('/')[0]
short = lambda p: norm(p).split('/evidence/')[1]


STATUS = {s['id']: s['status'] for s in scs}
FAILING = ('FAIL', 'BLOCKED', 'NEEDS MORE EVIDENCE')


def home_tc(folder, tcs):
    """Owner among the test cases that cite the file: failing test cases first (Backend-facing),
    and within that group the one whose evidence folder holds the file, else the first citing."""
    own = lambda t: folder == t or folder.startswith(t + '-')
    for pool in ([t for t in tcs if STATUS.get(t) in FAILING], list(tcs)):
        for t in pool:
            if own(t):
                return t
        if pool:
            return pool[0]
    return None


# ------------------------------------------------------------ assignment: screenshots and texts
img_cites = OrderedDict()
for s in scs:
    for p in s.get('evidence', []):
        if RR.is_img(p) or norm(p).endswith('.txt'):
            img_cites.setdefault(norm(p), []).append(s['id'])
NONTC = []  # (kind, owner id, text, evidence list)
for c in run.get('preflight', []):
    NONTC.append(('Pre-run check', c.get('id'), c.get('actual', ''), c.get('evidence', [])))
for x in run.get('side_effects', []):
    if isinstance(x, dict):
        NONTC.append(('Server-side change', x.get('item'), x.get('detail', ''), x.get('evidence', [])))
for o in data.get('observations', []):
    NONTC.append(('Observation', o.get('id'), o.get('text', ''), o.get('evidence', [])))
for a in data.get('ambiguities', []):
    NONTC.append(('Open question', a.get('ref'), a.get('question', ''), a.get('evidence', [])))
for d in data.get('defects', []):
    NONTC.append(('Defect', d.get('id'), d.get('title', ''), d.get('evidence', [])))
PRIMARY = {}
for p, tcs in img_cites.items():
    PRIMARY[p] = home_tc(folder_of(p), tcs)
for kind, oid, _, ev in NONTC:
    for p in ev:
        p = norm(p)
        if (RR.is_img(p) or p.endswith('.txt')) and p not in PRIMARY:
            PRIMARY[p] = f'{kind}: {oid}'


# ------------------------------------------------------------ assignment: API calls
def linked_caps(ev):
    return [os.path.dirname(norm(p)) for p in ev if norm(p).endswith(('api.log', 'api.json'))]


def match_calls(s, c):
    pools = [f for f in dict.fromkeys(linked_caps(s.get('evidence', []))) if f in CAPS] or list(CAPS)
    hits = [(f, i) for f in pools for i, x in enumerate(CAPS[f]['calls']) if x.get('path') == c.get('path') and x.get('method') == c.get('method')]
    same = [h for h in hits if CAPS[h[0]]['calls'][h[1]].get('status') == c.get('status')]
    hits = same or hits
    toks = [t for t in re.split(r'[\s,;]+', c.get('params') or '') if '=' in t]
    byp = [h for h in hits if toks and all(t.replace(' ', '') in CAPS[h[0]]['calls'][h[1]]['url'] for t in toks)]
    return byp or hits


call_cites = OrderedDict()   # (folder, i) -> [tc ids]
cite_hits = {}               # (tc, k) -> [(folder, i)]
for s in scs:
    for k, c in enumerate(s.get('api', [])):
        hs = match_calls(s, c)
        cite_hits[(s['id'], k)] = hs
        for h in hs:
            if s['id'] not in call_cites.setdefault(h, []):
                call_cites[h].append(s['id'])
CALL_PRIMARY = {h: home_tc(h[0].split('/evidence/')[1], tcs) for h, tcs in call_cites.items()}
# non-TC calls: endpoint named in the check / observation text, in its linked captures, not already shown
NONTC_CALLS = OrderedDict()   # (folder, i) -> owner; listed by URL / status / ms
NONTC_FULL = set()            # error calls: shown with full request and response
for err_pass in (False, True):
    for kind, oid, text, ev in NONTC:
        if kind == 'Defect':
            continue
        for f in dict.fromkeys(linked_caps(ev)):
            for i, x in enumerate(CAPS.get(f, {}).get('calls', [])):
                if (f, i) in CALL_PRIMARY:
                    continue
                name = x['path'].rstrip('/').split('/')[-1]
                if not err_pass and (f, i) not in NONTC_CALLS and re.search(r'\b' + re.escape(name) + r'\b', text):
                    NONTC_CALLS[(f, i)] = f'{kind}: {oid}'
                if err_pass and ((x.get('status') or 0) >= 400 or not x.get('status')):
                    NONTC_CALLS.setdefault((f, i), f'{kind}: {oid}')
                    NONTC_FULL.add((f, i))


def mapping_text():
    out = [f'### {RUN}']
    for s in scs:
        own = [short(p) for p in (norm(q) for q in s.get('evidence', []) if RR.is_img(q)) if PRIMARY.get(p) == s['id']]
        shared = [f'{short(p)} (→ {PRIMARY[p]})' for p in (norm(q) for q in s.get('evidence', []) if RR.is_img(q)) if PRIMARY.get(p) != s['id']]
        calls = []
        for k, c in enumerate(s.get('api', [])):
            for f, i in cite_hits[(s['id'], k)]:
                x = CAPS[f]['calls'][i]
                tag = '' if CALL_PRIMARY[(f, i)] == s['id'] else f' (→ {CALL_PRIMARY[(f, i)]})'
                calls.append(f'{x["method"]} {API_PREFIX.sub("", x["path"])} {x.get("status")} [{f.split("/evidence/")[1]} #{i + 1}]{tag}')
        out.append(f'{s["id"]} {s["status"]} | shots: {", ".join(own) or "-"}' + (f' | shared: {", ".join(shared)}' if shared else '')
                   + f' | api: {"; ".join(calls) or "-"}')
    out.append('NO TEST CASE:')
    for p, o in PRIMARY.items():
        if not o.startswith('TC-'):
            out.append(f'  {short(p)} -> {o}')
    for (f, i), o in NONTC_CALLS.items():
        x = CAPS[f]['calls'][i]
        out.append(f'  {x["method"]} {x["path"]} {x.get("status") or "no response"} [{f.split("/evidence/")[1]} #{i + 1}] -> {o}')
    unshown = sum(len(c['calls']) for c in CAPS.values()) - len(CALL_PRIMARY) - len(NONTC_CALLS)
    out.append(f'  calls not reproduced (stay in api.log/api.json): {unshown}')
    return '\n'.join(out)


if MAP:
    print(mapping_text()); sys.exit(0)

# ------------------------------------------------------------ rendering
shown_img, shown_call, shown_txt = Counter(), Counter(), Counter()


def caption(p):
    return meta.get(p) or CAPTIONS.get(p), (p not in meta and p in CAPTIONS)


def fig(p, owner):
    raw = open(RR.find_file(p), 'rb').read()
    mime = mimetypes.guess_type(p)[0] or 'image/jpeg'
    cap, written = caption(p)
    shown_img[p] += 1
    return (f'<figure><img src="data:{mime};base64,{base64.b64encode(raw).decode()}" alt="{e(short(p))}">'
            f'<figcaption><b>{e(owner)}</b> — <span dir="auto">{e(cap or "No description recorded")}</span>'
            f'<div class="fn">{e(short(p))}{" · caption written for this report" if written else ""}</div></figcaption></figure>')


def txt_block(p):
    t = open(RR.find_file(p), encoding='utf-8', errors='replace').read()
    shown_txt[p] += 1
    return f'<div class="log"><div class="apih"><b>Log</b> <code>{e(short(p))}</code> <span class="muted">{e(caption(p)[0] or "")}</span></div><pre dir="ltr">{e(t)}</pre></div>'


def call_full(f, i):
    c = CAPS[f]['calls'][i]
    shown_call[(f, i)] += 1
    st = c.get('status') or 0
    cls = 'fail' if (st >= 500 or st == 0) else 'warn' if st >= 400 else 'ok'
    where = f'{f.split("/evidence/")[1]}/api.json #{i + 1}'
    body = c.get('request_body')
    if body:
        body, n = REDACT.subn(r'\1<redacted in report>', body)
        if n:
            redactions.append(where)
    q = parse_qsl(urlsplit(c.get('url') or '').query, keep_blank_values=True)
    hdr = ' · '.join(f'{k}: {v}' for k, v in (c.get('headers') or {}).items())
    resp = c.get('response_body')
    return (f'<div class="api"><div class="apih"><code>{e(c.get("method"))}</code> <code class="path">{e(c.get("url"))}</code> '
            f'<span class="st {cls}">{e(st or "no response")}</span><span class="muted"> {e(c.get("ms") if c.get("ms") is not None else "-")} ms · {e(where)}</span></div>'
            + (f'<div class="small">Query: ' + ', '.join(f'<code>{e(k)}={e(v)}</code>' for k, v in q) + '</div>' if q else '')
            + f'<div class="small muted">Headers: {e(hdr) or "none captured"}</div>'
            + (f'<div class="lbl">Request body</div><pre dir="ltr">{e(body)}</pre>' if body else '')
            + '<div class="lbl">Response body</div>'
            + (f'<pre dir="ltr">{e(resp)}</pre>' if resp else '<p class="muted small">No response captured.</p>') + '</div>')


CATEGORY = {'Backend': 'Backend issue', 'Flutter': 'Flutter issue', 'React Native': 'React Native issue', 'Shared': 'Shared (Backend + app)',
            'Environment': 'Environment / test-data limitation', 'Product': 'Product / spec question'}


def category(s):
    st, own = s.get('status'), s.get('owner')
    if st == 'PASS':
        return '—'
    if st == 'NOT RUN':
        return 'Not executed (needs approval)'
    if st == 'NOT TESTED':
        return 'Test-data limitation'
    if st == 'NEEDS MORE EVIDENCE':
        return 'Owner not decided (needs more evidence)'
    owners = sorted({defects[x]['owner'] for x in s.get('defect_ids') or [] if x in defects})
    if owners and owners != [own]:
        return ' + '.join(CATEGORY.get(o, o) for o in owners)
    return CATEGORY.get(own, 'Not assigned')


def card(s):
    sid = s['id']
    kind = {'FAIL': 'defect', 'BLOCKED': 'blocked', 'NEEDS MORE EVIDENCE': 'nme', 'PASS': 'pass'}.get(s['status'], 'nt')
    ev = [norm(p) for p in s.get('evidence', [])]
    figs = ''.join(fig(p, sid) for p in ev if RR.is_img(p) and PRIMARY.get(p) == sid)
    notes = [f'Screenshot <code>{e(short(p))}</code> — shown under {e(PRIMARY[p])}.' for p in ev if RR.is_img(p) and PRIMARY.get(p) != sid]
    logs = ''.join(txt_block(p) for p in ev if p.endswith('.txt') and PRIMARY.get(p) == sid)
    notes += [f'Log <code>{e(short(p))}</code> — shown under {e(PRIMARY[p])}.' for p in ev if p.endswith('.txt') and PRIMARY.get(p) != sid]
    api = ''
    for k, c in enumerate(s.get('api', [])):
        api += (f'<div class="citeh"><b>{e(c.get("method"))} {e(c.get("path"))} → {e(c.get("status"))}</b>'
                + (f' · params: <code>{e(c.get("params"))}</code>' if c.get('params') else '')
                + (f'<div class="small" dir="auto">Key part: <code>{e(c.get("evidence_excerpt"))}</code></div>' if c.get('evidence_excerpt') else '') + '</div>')
        hs = cite_hits[(sid, k)]
        if not hs:
            api += '<div class="gap">Captured call not found in the run\'s captures.</div>'
        for f, i in hs:
            if CALL_PRIMARY[(f, i)] == sid and not shown_call[(f, i)]:
                api += call_full(f, i)
            elif CALL_PRIMARY[(f, i)] != sid:
                api += f'<p class="small muted">Same captured call ({e(f.split("/evidence/")[1])} #{i + 1}) — full request and response under {e(CALL_PRIMARY[(f, i)])}.</p>'
    code = ''.join(f'<div class="api"><code class="path">{e(c.get("file"))}</code><div class="small" dir="auto">{e(c.get("note"))}</div>'
                   + (f'<pre dir="ltr">{e(c.get("snippet"))}</pre>' if c.get('snippet') else '') + '</div>' for c in s.get('code_evidence', []))
    dl = ''.join(f'<li dir="auto"><b>{e(x)}</b> — {e(defects[x].get("title"))} · {e(defects[x].get("owner"))} · {e(defects[x].get("severity"))}</li>'
                 for x in s.get('defect_ids') or [] if x in defects)
    steps = ''.join(f'<li dir="auto">{e(x)}</li>' for x in s.get('steps', []))
    pre = s.get('preconditions')
    pre_txt = pre if isinstance(pre, str) else '; '.join(pre) if pre else 'Not captured'
    reason = RR.reason_of(s) or s.get('triage_reason')
    sev = RR.badge(s['severity'], 'sev-' + s['severity'].lower()) if s.get('severity') else ''
    files = ''.join(f'<li><code>{e(p)}</code></li>' for p in ev)
    return f'''
<div class="card-{kind}">
  <div class="dh"><b dir="auto">{e(sid)} — {e(s.get("title"))}</b><span>{RR.status_badge(s["status"])} {RR.badge(s.get("owner") or "—", "owner")} {sev}</span></div>
  <div class="meta">Rule / decision: {e(", ".join(s.get("refs", [])))} · Issue category: {e(category(s))}
    {(" · Original status: " + e(s["original_status"])) if s.get("original_status") and s["original_status"] != s["status"] else ""}</div>
  {f'<ul>{dl}</ul>' if dl else ''}
  <div class="lbl">Preconditions</div><p dir="auto">{e(pre_txt)}</p>
  {f'<div class="lbl">Steps</div><ol>{steps}</ol>' if steps else ''}
  <div class="grid2"><div><div class="lbl">Expected (from the rule)</div><p dir="auto">{e(s.get("expected"))}</p></div>
    <div><div class="lbl">Actual</div><p dir="auto">{e(s.get("actual"))}</p></div></div>
  {f'<div class="lbl">Reason</div><p dir="auto">{e(reason)}</p>' if reason else ''}
  {f'<div class="lbl">Notes</div><p dir="auto">{e(s.get("notes"))}</p>' if s.get("notes") else ''}
  {f'<div class="lbl">Screenshots</div><div class="shots">{figs}</div>' if figs else ''}
  <div class="lbl">API evidence</div>{api or '<p class="muted small">No API call cited by this result.</p>'}
  {f'<div class="lbl">Code evidence</div>{code}' if code else ''}
  {logs}
  {''.join(f'<p class="small muted">{n}</p>' for n in notes)}
  {f'<div class="lbl">Evidence files</div><ul class="small">{files}</ul>' if files else ''}
</div>'''


def nontc_block(kinds):
    out = ''
    for kind, oid, text, ev in NONTC:
        if kind not in kinds:
            continue
        owner = f'{kind}: {oid}'
        ev = [norm(p) for p in ev]
        figs = ''.join(fig(p, str(oid)) for p in ev if RR.is_img(p) and PRIMARY.get(p) == owner)
        logs = ''.join(txt_block(p) for p in ev if p.endswith('.txt') and PRIMARY.get(p) == owner)
        mine = [(f, i) for (f, i), o in NONTC_CALLS.items() if o == owner]
        rows = ''.join(f'<tr><td><code>{e(CAPS[f]["calls"][i]["method"])}</code></td><td><code>{e(CAPS[f]["calls"][i]["url"])}</code></td>'
                       f'<td>{e(CAPS[f]["calls"][i].get("status") or "no response")}</td><td>{e(CAPS[f]["calls"][i].get("ms"))}</td>'
                       f'<td>{e(CAPS[f]["calls"][i].get("accept_language") or "not captured")}</td><td>{e(f.split("/evidence/")[1])} #{i + 1}</td></tr>'
                       for f, i in mine if (f, i) not in NONTC_FULL)
        calls = ((f'<table class="small"><thead><tr><th>Method</th><th>URL</th><th>Status</th><th>ms</th><th>Accept-Language</th><th>Source</th></tr></thead>'
                  f'<tbody>{rows}</tbody></table>') if rows else '') + ''.join(call_full(f, i) for f, i in mine if (f, i) in NONTC_FULL)
        if figs or logs or calls:
            out += (f'<div class="card-ev"><b>{e(oid)}</b> <span class="small" dir="auto">{e(text[:300])}</span>'
                    + (f'<div class="shots">{figs}</div>' if figs else '') + logs + calls + '</div>')
    return out


CSS2 = """
.shots{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:6px 0}
.shots figure{margin:0;background:#fafbfd;border:1px solid var(--line);border-radius:8px;padding:6px;break-inside:avoid;text-align:center}
.shots img{display:block;margin:0 auto;max-width:100%;width:auto;height:auto;max-height:560px;border:1px solid var(--line);border-radius:6px}
.shots figcaption{max-width:none;word-break:normal;font-size:11.5px;color:var(--ink);text-align:start;margin-top:4px}
.fn{color:var(--muted);font:10.5px Consolas,monospace;word-break:break-all}
.card-pass{border-left:4px solid var(--pass)}.card-nt{border-left:4px solid var(--nt)}
.card-ev{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin:8px 0}
.citeh{margin-top:8px}.log{background:var(--bg);border-radius:8px;padding:8px 10px;margin:6px 0}
@media print{.shots img{max-height:118mm}pre{font-size:9.5px}}
"""


def main():
    findings = RR.validate(data, os.path.abspath(RUN))
    suites = OrderedDict()
    for s in scs:
        suites.setdefault(s.get('suite', 'General'), []).append(s)
    cards = ''.join(f'<h3>{e(n)} ({len(ss)})</h3>' + ''.join(card(s) for s in ss) for n, ss in suites.items())
    allrows = ''.join(f'<tr><td><b>{e(s["id"])}</b></td><td dir="auto">{e(s.get("title"))}</td><td>{RR.status_badge(s["status"])}</td>'
                      f'<td>{e(category(s))}</td><td>{e(", ".join(s.get("defect_ids") or []))}</td></tr>' for s in scs)
    pre_ev = nontc_block({'Pre-run check'})
    se_ev = nontc_block({'Server-side change'})
    obs_ev = nontc_block({'Observation', 'Open question', 'Defect'})
    body = (f'<h2>Summary — {ENV} run</h2>{RR.metrics_html(scs)}{RR.cycle_blockers_html(scs)}'
            f'<table><thead><tr><th>Test case</th><th>Scenario</th><th>Result</th><th>Issue category</th><th>Defect</th></tr></thead><tbody>{allrows}</tbody></table>'
            + f'<h2>Test cases ({len(scs)})</h2>{cards}'
            + RR.preflight_html(run) + pre_ev
            + RR.side_effects_html(run) + se_ev
            + RR.observations_html(data) + RR.extras(data) + obs_ev
            + RR.limitations_html(run) + '@@LIM@@')
    # ---------------- checks
    check = []
    chk = lambda n, ok, d='': check.append({'check': n, 'ok': bool(ok), 'detail': d})
    chk('every screenshot under evidence/ shown exactly once', all(shown_img[p] == 1 for p in IMGS),
        str({short(p): shown_img[p] for p in IMGS if shown_img[p] != 1}))
    miss = [(s['id'], short(p)) for s in scs for p in s.get('evidence', []) if RR.is_img(p) and not PRIMARY.get(norm(p))]
    chk('every screenshot a test case cites is shown under that test case or under a test case that also cites it', not miss, str(miss))
    wrong = [(short(p), o) for p, o in PRIMARY.items() if o.startswith('TC-') and o not in img_cites.get(p, [])]
    chk('no screenshot placed under a test case that does not cite it', not wrong, str(wrong))
    cited_missing = [(t, k) for (t, k), hs in cite_hits.items() if not hs]
    chk('every cited API call found in a capture', not cited_missing, str(cited_missing))
    chk('every cited API call shown in full exactly once', all(shown_call[h] == 1 for h in CALL_PRIMARY),
        str([h for h in CALL_PRIMARY if shown_call[h] != 1]))
    wrongc = [h for h, o in CALL_PRIMARY.items() if o not in call_cites[h]]
    chk('no API call placed under a test case that does not cite it', not wrongc, str(wrongc))
    chk('every text log shown exactly once', all(shown_txt[p] == 1 for p in TXTS), str({short(p): shown_txt[p] for p in TXTS if shown_txt[p] != 1}))
    vis = html.unescape(re.sub(r'data:image/[a-z]+;base64,[A-Za-z0-9+/=]+', '', body))
    rx = {'JWT': r'eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}', 'bearer': r'(?i)bearer\s+(?!<redacted)[A-Za-z0-9._\-]{12,}',
          'token': r'(?i)"?(access_?token|refresh_?token|token)"?\s*[:=]\s*"?(?!<redacted)[A-Za-z0-9._\-]{16,}',
          'password': r'(?i)"?password"?\s*[:=]\s*"?(?!<redacted|null\b|true\b|false\b)[^\s",}<]{3,}', 'firebase': r'(?i)firebaseDeviceId"?\s*[:=]\s*"?(?!<redacted)[A-Za-z0-9:_\-]{12,}',
          'biometric': r'(?im)^\s*(signature|challenge)\s*:\s*(?!<redacted)\S{8,}'}
    hits = {k: len(re.findall(v, vis)) for k, v in rx.items()}
    chk('secret scan', not any(hits.values()), str({k: v for k, v in hits.items() if v}))
    emb = {hashlib.sha256(base64.b64decode(b)).hexdigest() for b in re.findall(r'data:image/[a-z]+;base64,([A-Za-z0-9+/=]+)', body)}
    chk('embedded images byte-identical to the originals', emb == {hashlib.sha256(open(p, 'rb').read()).hexdigest() for p in IMGS})
    chk('no navigation / go-to links', '<a href' not in body and 'go to it' not in body)
    unshown = sum(len(c['calls']) for c in CAPS.values()) - len(CALL_PRIMARY) - len(NONTC_CALLS)
    lim = [f'API calls that no test case cites and no check or observation names ({unshown}) are not reproduced; they remain in the original '
           '<code>api.log</code> / <code>api.json</code> files of each evidence folder.',
           'Bodies are as printed by the app logger (PrettyDioLogger): content complete, some JSON commas missing. The capture never logs Authorization.',
           'A screenshot or call cited by several test cases is shown once, under the test case whose evidence folder holds it (otherwise the first '
           'that cites it); the other test cases say where it is.']
    if redactions:
        lim.append('Hidden in this report only (capture unchanged): biometric challenge / signature in ' + e(', '.join(sorted(set(redactions)))) + '.')
    if CAPTIONS:
        lim.append(f'{sum(1 for p in IMGS if p not in meta)} screenshots have no description in results.json; their captions were written for this report from the screenshot.')
    body = body.replace('@@LIM@@', '<h3>Report notes</h3><ul>' + ''.join(f'<li>{x}</li>' for x in lim) + '</ul>')
    ok = all(c['ok'] for c in check) and not [f for f in findings if f['level'] == 'ERROR']
    banner = (f'<div class="{"vok" if ok else "vbad"}"><b>Report check {"PASSED" if ok else "FAILED"}: {len(IMGS)} screenshots (each once), '
              f'{len(CALL_PRIMARY) + len(NONTC_FULL)} API calls in full (+{len(NONTC_CALLS) - len(NONTC_FULL)} listed by URL),{len(TXTS)} logs; results validation {len([f for f in findings if f["level"] == "ERROR"])} errors.</b></div>')
    title = f'{run.get("app", PROFILE["project"]["display_name"])} — Final QA report — {ENV} — {run.get("date") or ""}'
    page = RR.page(title, run, banner + body, findings, link=False).replace('</style>', CSS2 + '</style>', 1)
    open(OUT, 'w', encoding='utf-8').write(page)
    json.dump({'ok': ok, 'checks': check}, open(OUT + '.check.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for c in check:
        print(('OK   ' if c['ok'] else 'FAIL ') + c['check'] + ('' if c['ok'] else '  -> ' + c['detail']))
    print(f'{OUT}: {os.path.getsize(OUT) / 1048576:.1f} MB · calls shown {len(CALL_PRIMARY)} TC + {len(NONTC_CALLS)} other · not reproduced {unshown} · {"PASSED" if ok else "FAILED"}')
    sys.exit(0 if ok else 1)


main()
