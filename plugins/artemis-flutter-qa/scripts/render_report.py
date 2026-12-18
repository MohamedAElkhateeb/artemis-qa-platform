#!/usr/bin/env python3
"""Render $QA_DIR/results.json (<runs.dir>/run-YYYY-MM-DD-<env>/results.json) into self-contained HTML reports (flutter-qa format), and validate it.

Usage: render_report.py $QA_DIR/results.json $QA_DIR/report
Writes:
  $QA_DIR/report/summary.html        all suites: validation, cycle blockers, completion, defect list,
                                server-side changes, limitations, pre-run checks, evidence index
  $QA_DIR/report/<suite>.html        one detailed report per suite
  $QA_DIR/report/validation.json     every validation finding (ERROR / WARNING)
Exit code: 0 = no validation errors, 1 = validation errors (the reports say so at the top).
Schema: schemas/results.schema.json (schema v2; v1 files still render, with warnings).
No third-party packages.
"""
import base64
import hashlib
import html
import json
import mimetypes
import os
import re
import sys
from collections import Counter, OrderedDict

STATUSES = ["PASS", "FAIL", "BLOCKED", "NEEDS MORE EVIDENCE", "NOT TESTED", "NOT APPLICABLE", "NOT RUN"]
STATUS_HELP = {
    "PASS": "Matches the quoted expected; screen and API both checked.",
    "FAIL": "Contradicts the rule, with screen + API / code evidence.",
    "BLOCKED": "Could not reach or finish the step (prior failure, environment, spec ambiguous).",
    "NEEDS MORE EVIDENCE": "Looks wrong, but the evidence cannot prove who or what.",
    "NOT TESTED": "The state the scenario needs did not exist during the run (condition not produced).",
    "NOT APPLICABLE": "The step or feature is not part of the flow the app / backend actually presented, and the rule marks it conditional.",
    "NOT RUN": "In scope and possible, but not executed (e.g. waiting for approval).",
}
PREFLIGHT_STATUSES = ["PASS", "FAIL", "PARTIAL", "NOT CAPTURED"]
OWNERS = ["Backend", "Flutter", "React Native", "Shared", "Product", "Environment", "Unknown"]
SEV_ORDER = {"Critical": 0, "Major": 1, "Minor": 2, "Low": 3}
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
IMG_MAGIC = {b"\xff\xd8\xff": "jpg", b"\x89PNG": "png", b"RIFF": "webp"}
BASE_DIRS = ["."]


# ---------------------------------------------------------------- helpers
def e(v):
    return html.escape("" if v is None else str(v))


def slug(s):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s or "General").strip("_") or "General"


def norm(p):
    return str(p).replace("\\", "/")


def badge(text, kind):
    return f'<span class="b b-{kind}">{e(text)}</span>'


def status_badge(s):
    return badge(s, {"PASS": "pass", "FAIL": "fail", "BLOCKED": "blocked", "NEEDS MORE EVIDENCE": "nme",
                     "NOT TESTED": "nt", "NOT APPLICABLE": "na", "PARTIAL": "blocked",
                     "NOT CAPTURED": "muted"}.get(s, "muted"))


def find_file(p):
    for base in BASE_DIRS:
        full = os.path.join(base, p)
        if os.path.isfile(full):
            return full
    return None


def is_img(p):
    return str(p).lower().endswith(IMG_EXT)


def ev_type(p):
    p = str(p).lower()
    if is_img(p):
        return "Screenshot"
    if p.endswith("api.json") or p.endswith("api.log"):
        return "API"
    if p.endswith((".log", ".txt")):
        return "Log"
    return "Other"


def shot(p):
    full = find_file(p)
    if full:
        mime = mimetypes.guess_type(full)[0] or "image/png"
        with open(full, "rb") as f:
            data = base64.b64encode(f.read()).decode()
        return f'<figure><img src="data:{mime};base64,{data}" alt="{e(p)}"><figcaption>{e(p)}</figcaption></figure>'
    return f'<div class="missing">Screenshot not found: <code>{e(p)}</code></div>'


def li_list(items):
    return "".join(f"<li dir='auto'>{e(x)}</li>" for x in items)


def api_short(s):
    return "; ".join("{} {} -> {}".format(c.get("method"), c.get("path"), c.get("status")) for c in s.get("api", []))


def reason_of(s):
    return s.get("reason") or s.get("blocked_reason")


# ---------------------------------------------------------------- FAIL completeness
def missing_fail_fields(s):
    """Every FAIL must carry: steps, expected, actual, screenshot, API or code evidence,
    owner, severity and the rule/decision reference."""
    miss = []
    if not s.get("steps"):
        miss.append("steps")
    for k in ("expected", "actual"):
        if not s.get(k):
            miss.append(k)
    if not any(is_img(x) for x in s.get("evidence", [])):
        miss.append("screenshot")
    if not s.get("api") and not s.get("code_evidence"):
        miss.append("API or code evidence")
    if not s.get("owner") or s.get("owner") == "Unknown":
        miss.append("owner")
    if not s.get("severity"):
        miss.append("severity")
    if not s.get("refs"):
        miss.append("rule/decision reference")
    return miss


# ---------------------------------------------------------------- validation
def referenced(data):
    """{normalised path: [who references it]}"""
    refs = {}

    def add(p, who):
        refs.setdefault(norm(p), []).append(who)
    for s in data.get("scenarios", []):
        for p in s.get("evidence", []):
            add(p, s["id"])
    for c in data.get("run", {}).get("preflight", []):
        for p in c.get("evidence", []):
            add(p, c.get("id", "PRE"))
    for x in data.get("run", {}).get("side_effects", []):
        if isinstance(x, dict):
            for p in x.get("evidence", []):
                add(p, "server change: " + str(x.get("item")))
    for o in data.get("observations", []):
        for p in o.get("evidence", []):
            add(p, o.get("id", "OBS"))
    for a in data.get("ambiguities", []):
        for p in a.get("evidence", []):
            add(p, "question " + str(a.get("ref")))
    for d in data.get("defects", []):
        for p in d.get("evidence", []):
            add(p, d.get("id", "DEF"))
    return refs


def evidence_files(results_dir):
    root = os.getcwd()  # evidence paths in results.json are relative to the repo root
    files = []
    for dp, _, fns in os.walk(os.path.join(results_dir, "evidence")):
        for fn in fns:
            files.append(norm(os.path.relpath(os.path.join(dp, fn), root)))
    return sorted(files)


def load_captures(files):
    """{folder: [calls]} from every api.json, plus a list of unreadable files."""
    caps, bad = {}, []
    for f in files:
        if os.path.basename(f) != "api.json":
            continue
        full = find_file(f)
        try:
            with open(full, encoding="utf-8") as fh:
                j = json.load(fh)
            caps[os.path.dirname(f)] = j.get("calls", j if isinstance(j, list) else [])
        except Exception as ex:  # noqa: BLE001
            bad.append((f, f"not valid JSON: {ex}"))
    return caps, bad


def validate(data, results_dir):
    out = []

    def add(level, where, msg):
        out.append({"level": level, "where": where, "message": msg})
    run = data.get("run", {})
    scs = data.get("scenarios", [])
    ids = [s.get("id") for s in scs]
    for sid, n in Counter(ids).items():
        if n > 1:
            add("ERROR", sid, f"scenario id used {n} times")
    refs = referenced(data)
    files = evidence_files(results_dir)

    # files: existence, validity, duplicates
    for p in sorted(refs):
        if not find_file(p):
            add("ERROR", ", ".join(refs[p]), f"evidence file missing: {p}")
    hashes = {}
    for f in files:
        full = find_file(f)
        if not full:
            continue
        size = os.path.getsize(full)
        if size == 0:
            add("ERROR", f, "evidence file is empty")
            continue
        with open(full, "rb") as fh:
            raw = fh.read()
        if is_img(f) and not any(raw.startswith(m) for m in IMG_MAGIC):
            add("ERROR", f, "image file is not a valid JPG/PNG/WEBP")
        hashes.setdefault(hashlib.sha256(raw).hexdigest(), []).append(f)
    for same in hashes.values():
        if len(same) > 1:
            add("WARNING", ", ".join(same), "identical evidence files (same SHA-256)")
    caps, bad = load_captures(files)
    for f, why in bad:
        add("ERROR", f, why)
    log_dirs = {os.path.dirname(p) for p in refs if p.endswith("api.log")}
    for f in files:
        if f in refs:
            continue
        if os.path.basename(f) == "api.json" and os.path.dirname(f) in log_dirs:
            continue
        add("WARNING", f, "evidence file not referenced by any result")
    for s in scs:
        for p, n in Counter(norm(x) for x in s.get("evidence", [])).items():
            if n > 1:
                add("WARNING", s["id"], f"evidence listed {n} times: {p}")

    # statuses, required fields, consistency with evidence
    for s in scs:
        sid, st = s.get("id"), s.get("status")
        if st not in STATUSES:
            add("ERROR", sid, f"unknown status '{st}'")
            continue
        if st == "FAIL":
            gaps = missing_fail_fields(s)
            if gaps:
                add("ERROR", sid, "FAIL record missing: " + ", ".join(gaps))
        if "device_executed" not in s:
            add("WARNING", sid, "device_executed not recorded")
        elif st in ("PASS", "FAIL") and not s.get("device_executed"):
            add("ERROR", sid, f"{st} without device execution (API or code checks alone are not a device result)")
        elif st == "NOT RUN" and s.get("device_executed"):
            add("ERROR", sid, "NOT RUN but device_executed is true")
        if s.get("device_executed") and not s.get("evidence"):
            add("ERROR", sid, "device_executed is true but no evidence file is linked")
        if st in ("BLOCKED", "NOT TESTED", "NOT APPLICABLE", "NOT RUN", "NEEDS MORE EVIDENCE") and not (
                reason_of(s) or s.get("triage_reason") or s.get("actual")):
            add("WARNING", sid, f"{st} without a reason")
        if "preconditions" not in s:
            add("WARNING", sid, "preconditions not recorded")
        if s.get("original_status") and s["original_status"] != st:
            logged = any(c.get("scenario") == sid and c.get("field") == "status"
                         for c in data.get("revision_log", {}).get("changes", []))
            if not logged:
                add("ERROR", sid, "status changed from original_status without a revision_log entry")
        # every cited API call must exist, with the same status, in a capture the scenario links
        linked = {os.path.dirname(norm(p)) for p in s.get("evidence", []) if norm(p).endswith(("api.log", "api.json"))}
        for c in s.get("api", []):
            hits = [(folder, x) for folder, calls in caps.items() for x in calls
                    if x.get("path") == c.get("path") and x.get("method") == c.get("method")]
            if not caps:
                break
            if not hits:
                add("ERROR", sid, f"cited call {c.get('method')} {c.get('path')} not found in any API capture")
                continue
            if c.get("status") is not None and not any(x.get("status") == c.get("status") for _, x in hits):
                add("ERROR", sid, f"cited status {c.get('status')} for {c.get('path')} differs from the capture "
                                  f"({sorted({x.get('status') for _, x in hits})})")
            if not any(folder in linked for folder, _ in hits):
                add("WARNING", sid, f"cited call {c.get('path')} is in {sorted({f for f, _ in hits})} "
                                    f"but that capture is not in the scenario's evidence list")

    # defects
    defects = data.get("defects", [])
    if scs and any(s.get("status") == "FAIL" for s in scs) and not defects:
        add("WARNING", "defects", "no defect list (schema v2 expects one row per defect)")
    known = set(ids)
    linked_fail = set()
    for did, n in Counter(d.get("id") for d in defects).items():
        if n > 1:
            add("ERROR", did, f"defect id used {n} times")
    for d in defects:
        if not d.get("scenarios"):
            add("ERROR", d.get("id"), "defect has no linked test case")
        for sid in d.get("scenarios", []):
            if sid not in known:
                add("ERROR", d.get("id"), f"defect links unknown scenario {sid}")
            linked_fail.add(sid)
        for k in ("owner", "severity"):
            if not d.get(k):
                add("ERROR", d.get("id"), f"defect missing {k}")
    if defects:
        for s in scs:
            if s.get("status") == "FAIL" and s["id"] not in linked_fail:
                add("ERROR", s["id"], "FAIL not linked to any defect")

    # run block
    if not run.get("preflight"):
        add("WARNING", "run", "pre-run checks (run.preflight) not recorded")
    for c in run.get("preflight", []):
        if c.get("status") not in PREFLIGHT_STATUSES:
            add("ERROR", c.get("id"), f"unknown pre-run status '{c.get('status')}'")
        if not c.get("source"):
            add("WARNING", c.get("id"), "pre-run check without a source")
    for k in ("account", "build", "environment"):
        if not run.get(k):
            add("WARNING", "run", f"run.{k} not recorded")
    if "side_effects" not in run:
        add("WARNING", "run", "server-side changes (run.side_effects) not recorded")
    if "limitations" not in run:
        add("WARNING", "run", "limitations (run.limitations) not recorded")
    return out


# ---------------------------------------------------------------- metrics
def metrics(scs):
    c = Counter(s.get("status", "NOT RUN") for s in scs)
    total = len(scs)
    in_scope = total - c["NOT APPLICABLE"]
    verdict = c["PASS"] + c["FAIL"]
    return {"counts": c, "total": total, "in_scope": in_scope, "verdict": verdict,
            "coverage": (verdict / in_scope * 100) if in_scope else 0.0,
            "pass_rate": (c["PASS"] / verdict * 100) if verdict else 0.0,
            "device": sum(1 for s in scs if s.get("device_executed"))}


def metrics_html(scs):
    m = metrics(scs)
    c = m["counts"]
    cls = {"PASS": "pass", "FAIL": "fail", "BLOCKED": "blocked", "NEEDS MORE EVIDENCE": "nme"}
    tiles = "".join(f'<div class="tile"><div class="n {cls.get(k, "")}">{c[k]}</div><div class="l">{e(k.title())}</div></div>'
                    for k in STATUSES)
    return (f'<div class="tiles7">{tiles}</div>'
            f'<table class="mt"><tbody>'
            f'<tr><td>Total scenarios</td><td><b>{m["total"]}</b></td><td class="muted">all statuses</td></tr>'
            f'<tr><td>In scope</td><td><b>{m["in_scope"]}</b></td><td class="muted">total − NOT APPLICABLE</td></tr>'
            f'<tr><td>Verdict reached</td><td><b>{m["verdict"]}</b></td><td class="muted">PASS + FAIL</td></tr>'
            f'<tr><td>Execution coverage</td><td><b>{m["coverage"]:.0f}%</b></td><td class="muted">(PASS + FAIL) ÷ in scope. BLOCKED, NOT TESTED, NOT RUN and NEEDS MORE EVIDENCE count as not verified.</td></tr>'
            f'<tr><td>Pass rate</td><td><b>{m["pass_rate"]:.0f}%</b></td><td class="muted">PASS ÷ (PASS + FAIL)</td></tr>'
            f'<tr><td>Executed on the device</td><td><b>{m["device"]}</b></td><td class="muted">device_executed = true</td></tr>'
            f'</tbody></table>')


# ---------------------------------------------------------------- sections
def validation_banner(findings, link=True):
    errs = [f for f in findings if f["level"] == "ERROR"]
    warns = [f for f in findings if f["level"] == "WARNING"]
    more = " — details in the summary report" if link else ""
    if errs:
        return (f'<div class="vbad"><b>Report validation FAILED: {len(errs)} error(s), {len(warns)} warning(s){more}.</b> '
                f'Do not treat this report as final until the errors are fixed.</div>')
    if warns:
        return f'<div class="vwarn"><b>Report validation passed with {len(warns)} warning(s){more}.</b></div>'
    return '<div class="vok"><b>Report validation passed: 0 errors, 0 warnings.</b></div>'


def validation_html(findings):
    if not findings:
        return "<h2>Validation</h2>" + validation_banner(findings, False)
    rows = "".join(f"<tr><td>{badge(f['level'], 'fail' if f['level'] == 'ERROR' else 'blocked')}</td>"
                   f"<td><code>{e(f['where'])}</code></td><td dir='auto'>{e(f['message'])}</td></tr>" for f in findings)
    return (f"<h2>Validation</h2>{validation_banner(findings, False)}<table><thead><tr><th>Level</th><th>Where</th>"
            f"<th>Finding</th></tr></thead><tbody>{rows}</tbody></table>")


def card(s, kind):
    ev = s.get("evidence", [])
    shots = "".join(shot(x) for x in ev if is_img(x))
    files = "".join(f"<li><code>{e(x)}</code></li>" for x in ev)
    steps = "".join(f"<li dir=\"auto\">{e(x)}</li>" for x in s.get("steps", []))
    sev = badge(s.get("severity", "—"), "sev-" + str(s.get("severity", "")).lower()) if s.get("severity") else ""
    cb = badge("CYCLE BLOCKER", "cb") if s.get("cycle_blocker") else ""
    meta = []
    if s.get("related_ids"):
        meta.append("Related: " + ", ".join(s["related_ids"]))
    if s.get("defect_ids"):
        meta.append("Defect(s): " + ", ".join(s["defect_ids"]))
    if "device_executed" in s:
        meta.append("Executed on device: " + ("Yes" if s.get("device_executed") else "No")
                    + (f" ({s.get('device_executed_basis')})" if s.get("device_executed_basis") else ""))
    if s.get("original_status") and s.get("original_status") != s.get("status"):
        meta.append(f"Original status: {s['original_status']} (see revision log)")
    meta_html = "".join(f'<div class="meta" dir="auto">{e(x)}</div>' for x in meta)
    code = "".join(
        f'<div class="api"><code class="path">{e(c.get("file"))}</code>'
        f'<div class="small" dir="auto">{e(c.get("note"))}</div>'
        + (f'<pre dir="ltr">{e(c.get("snippet"))}</pre>' if c.get("snippet") else "") + "</div>"
        for c in s.get("code_evidence", []))
    gaps = missing_fail_fields(s) if s.get("status") == "FAIL" else []
    gap_html = f'<div class="gap">Incomplete FAIL record — missing: {e(", ".join(gaps))}</div>' if gaps else ""
    pre = s.get("preconditions")
    pre_txt = pre if isinstance(pre, str) else "; ".join(pre) if pre else "Not captured"
    reason = reason_of(s)
    return f"""
<div class="card-{kind}">
  <div class="dh"><b dir="auto">{e(s['id'])} — {e(s.get('title'))}</b>
    <span>{cb} {status_badge(s.get('status'))} {badge(s.get('owner', 'Unknown'), 'owner')} {sev}</span></div>
  {gap_html}
  <div class="meta">Rule / decision: {e(', '.join(s.get('refs', [])))} · Environment: {e(s.get('environment', '-'))}</div>
  {meta_html}
  {f'<div class="lbl">Impact</div><p dir="auto">{e(s.get("impact"))}</p>' if s.get('impact') else ''}
  <div class="lbl">Preconditions</div><p dir="auto">{e(pre_txt)}</p>
  {f'<div class="lbl">Steps to reproduce</div><ol>{steps}</ol>' if steps else ''}
  <div class="grid2">
    <div><div class="lbl">Expected (from the rule)</div><p dir="auto">{e(s.get('expected'))}</p></div>
    <div><div class="lbl">Actual</div><p dir="auto">{e(s.get('actual'))}</p></div>
  </div>
  {f'<div class="lbl">Reason</div><p dir="auto">{e(reason)}</p>' if reason else ''}
  <div class="lbl">API evidence</div>{api_block(s.get('api', []))}
  {f'<div class="lbl">Code evidence</div>{code}' if code else ''}
  <div class="lbl">Why this owner / status</div><p dir="auto">{e(s.get('triage_reason', '—'))}</p>
  {f'<div class="lbl">Notes</div><p dir="auto">{e(s.get("notes"))}</p>' if s.get('notes') else ''}
  {f'<div class="lbl">Screenshots</div><div class="shots">{shots}</div>' if shots else ''}
  {f'<div class="lbl">Evidence files</div><ul>{files}</ul>' if files else ''}
</div>"""


def api_block(calls):
    if not calls:
        return '<p class="muted">No API call linked to this result.</p>'
    out = []
    for c in calls:
        s = c.get("status") or 0
        cls = "fail" if (s >= 500 or s == 0) else "warn" if s >= 400 else "ok"
        excerpt = c.get("evidence_excerpt")
        out.append(
            f'<div class="api"><div class="apih"><code>{e(c.get("method"))}</code> '
            f'<code class="path">{e(c.get("path"))}</code> <span class="st {cls}">{e(s)}</span>'
            f'<span class="muted"> {e(c.get("ms", "-"))} ms · env: {e(c.get("environment", "-"))}'
            f' · Accept-Language: {e(c.get("accept_language", "-"))}</span></div>'
            + (f'<div class="muted small">Params: <code>{e(c.get("params"))}</code></div>' if c.get("params") else "")
            + (f'<pre dir="ltr">{e(excerpt)}</pre>' if excerpt else "")
            + "</div>")
    return "".join(out)


def preflight_html(run):
    pf = run.get("preflight", [])
    if not pf:
        return "<h2>Pre-run checks</h2><div class='gap'>Not recorded for this run.</div>"
    rows = "".join(
        f"<tr><td><b>{e(c.get('id'))}</b></td><td dir='auto'>{e(c.get('title'))}</td><td>{status_badge(c.get('status', 'NOT CAPTURED'))}</td>"
        f"<td>{e(c.get('time', 'Not captured'))}</td><td dir='auto'>{e(c.get('actual'))}</td><td dir='auto' class='small'>{e(c.get('source', 'Not captured'))}</td></tr>"
        for c in pf)
    return (f"<h2>Pre-run checks</h2><table><thead><tr><th>ID</th><th>Check</th><th>Result</th><th>Time</th><th>Actual</th>"
            f"<th>Source</th></tr></thead><tbody>{rows}</tbody></table>")


def defects_html(data, suite=None):
    ds = [d for d in data.get("defects", []) if suite is None or d.get("suite") in (None, suite)]
    if not ds:
        return ""
    ds.sort(key=lambda d: (SEV_ORDER.get(d.get("severity"), 9), d.get("id", "")))
    rows = "".join(
        f"<tr><td><b>{e(d.get('id'))}</b>{' ' + badge('CB', 'cb') if d.get('cycle_blocker') else ''}</td>"
        f"<td dir='auto'>{e(d.get('title'))}"
        + (f"<div class='small muted' dir='auto'>{e(d.get('same_cause_check'))}</div>" if d.get("same_cause_check") else "")
        + (f"<div class='small muted' dir='auto'>{e(d.get('note'))}</div>" if d.get("note") else "")
        + f"</td><td>{e(d.get('owner'))}</td><td>{e(d.get('severity'))}</td><td>{e(', '.join(dict.fromkeys(d.get('refs', []) + d.get('related_ids', []))))}</td>"
        f"<td>{e(', '.join(d.get('scenarios', [])))}</td><td class='small'><code>{e(', '.join(d.get('evidence', [])))}</code></td></tr>"
        for d in ds)
    return (f"<h2>Defect list ({len(ds)})</h2><p class='muted small'>One row per defect. A defect seen in several scenarios is "
            f"listed once with every scenario; similar-looking problems stay separate unless the same cause was confirmed.</p>"
            f"<table><thead><tr><th>Defect</th><th>Problem</th><th>Owner</th><th>Severity</th><th>Rule / decision</th>"
            f"<th>Seen in</th><th>Evidence</th></tr></thead><tbody>{rows}</tbody></table>")


def observations_html(data, suite=None):
    obs = [o for o in data.get("observations", []) if suite is None or o.get("suite") in (None, suite)]
    if not obs:
        return ""
    rows = "".join(
        f"<tr><td><b>{e(o.get('id'))}</b></td><td>{e(o.get('severity', 'Info'))}</td><td dir='auto'>{e(o.get('text'))}</td>"
        f"<td class='small'><code>{e(', '.join(o.get('evidence', [])))}</code></td></tr>" for o in obs)
    return (f"<h2>Observations ({len(obs)})</h2><p class='muted small'>Seen during the run, with no product rule or expected "
            f"behaviour behind them. Not counted as FAIL.</p><table><thead><tr><th>ID</th><th>Severity</th><th>Observation</th>"
            f"<th>Evidence</th></tr></thead><tbody>{rows}</tbody></table>")


def side_effects_html(run):
    se = run.get("side_effects")
    nd = run.get("not_done", [])
    if se is None:
        return "<h2>Server-side changes</h2><div class='gap'>Not recorded for this run.</div>"
    rows = ""
    for x in se:
        if isinstance(x, str):
            rows += f"<tr><td colspan='6' dir='auto'>{e(x)}</td></tr>"
            continue
        rows += (f"<tr><td>{e(x.get('type'))}</td><td dir='auto'><b>{e(x.get('item'))}</b></td><td>{e(x.get('scenario'))}</td>"
                 f"<td>{e(x.get('time', 'Not captured'))}</td><td dir='auto'>{e(x.get('detail'))}</td>"
                 f"<td class='small'><code>{e(', '.join(x.get('evidence', [])))}</code></td></tr>")
    table = (f"<table><thead><tr><th>Type</th><th>Item</th><th>Scenario</th><th>Time</th><th>Detail</th><th>Evidence</th></tr></thead>"
             f"<tbody>{rows}</tbody></table>") if rows else "<p>No confirmed server-side change.</p>"
    return (f"<h2>Server-side changes made by this run</h2>{table}"
            + (f"<div class='lbl'>Not done</div><ul>{li_list(nd)}</ul>" if nd else ""))


def limitations_html(run):
    lim = run.get("limitations")
    if lim is None:
        return "<h2>Limitations</h2><div class='gap'>Not recorded for this run.</div>"
    return f"<h2>Limitations</h2><ul>{li_list(lim)}</ul>" if lim else "<h2>Limitations</h2><p>None recorded.</p>"


def revision_html(data):
    rl = data.get("revision_log")
    if not rl:
        return ""
    ch = rl.get("changes", [])
    important = [c for c in ch if c.get("field") in ("status", "steps", "evidence", "proposed -> observations")
                 or str(c.get("field", "")).startswith("ambiguities")]
    rows = "".join(
        f"<tr><td><b>{e(c.get('scenario'))}</b></td><td>{e(c.get('field'))}</td><td dir='auto' class='small'>{e(json.dumps(c.get('old'), ensure_ascii=False))}</td>"
        f"<td dir='auto' class='small'>{e(json.dumps(c.get('new'), ensure_ascii=False))}</td><td dir='auto' class='small'>{e(c.get('reason'))}</td>"
        f"<td class='small'><code>{e(c.get('source'))}</code></td></tr>" for c in important)
    counts = Counter(c.get("field") for c in ch)
    return (f"<h2>Revision log</h2><p class='muted small'>Migration {e(rl.get('migrated'))}, schema {e(rl.get('from_schema'))} → "
            f"{e(rl.get('to_schema'))}. Backup: <code>{e(rl.get('backup'))}</code>. {len(ch)} field changes in total "
            f"({e(', '.join(f'{k}: {v}' for k, v in counts.items()))}). Rows below: status, steps, evidence links and moved items.</p>"
            f"<table><thead><tr><th>Scenario</th><th>Field</th><th>Old</th><th>New</th><th>Reason</th><th>Source</th></tr></thead>"
            f"<tbody>{rows}</tbody></table>")


def evidence_index_html(data, results_dir):
    refs = referenced(data)
    meta = {norm(k): v for k, v in data.get("evidence_meta", {}).items()}
    files = evidence_files(results_dir)
    log_dirs = {os.path.dirname(p) for p in refs if p.endswith("api.log")}
    rows = ""
    for f in files:
        who = refs.get(f)
        if not who and os.path.basename(f) == "api.json" and os.path.dirname(f) in log_dirs:
            who_txt = "(structured copy of the linked api.log)"
        else:
            who_txt = ", ".join(dict.fromkeys(who)) if who else "— not referenced"
        rows += (f"<tr><td><code>{e(f)}</code></td><td>{e(ev_type(f))}</td><td dir='auto'>{e(meta.get(f, 'Not captured'))}</td>"
                 f"<td dir='auto'>{e(who_txt)}</td></tr>")
    for p in sorted(set(refs) - set(files)):
        rows += f"<tr><td><code>{e(p)}</code></td><td>{e(ev_type(p))}</td><td class='fail'>MISSING</td><td>{e(', '.join(refs[p]))}</td></tr>"
    code_rows = "".join(
        f"<tr><td><code>{e(c.get('file'))}</code></td><td>Code</td><td dir='auto'>{e(c.get('note'))}</td><td>{e(s['id'])}</td></tr>"
        for s in data.get("scenarios", []) for c in s.get("code_evidence", []))
    return (f"<h2>Evidence index</h2><p class='muted small'>{len(files)} files under the evidence folder, plus code references. "
            f"Validation results for these files are in the Validation section.</p>"
            f"<table><thead><tr><th>File / location</th><th>Type</th><th>Description</th><th>Linked to</th></tr></thead>"
            f"<tbody>{rows}{code_rows}</tbody></table>")


def extras(data, suite=None):
    def pick(items):
        return [x for x in items if suite is None or x.get("suite") in (None, suite)]
    amb = "".join(f"<li dir='auto'><b>{e(a.get('ref'))}</b>: {e(a.get('question'))}"
                  + (f" <span class='small muted'>Evidence: <code>{e(', '.join(a['evidence']))}</code></span>" if a.get("evidence") else "")
                  + "</li>" for a in pick(data.get("ambiguities", [])))
    prop = "".join(f"<li dir='auto'><b>{e(p.get('title'))}</b> — {e(p.get('reason'))}</li>" for p in pick(data.get("proposed", [])))
    return ((f"<h2>Open questions for Product / Business Logic</h2><ul>{amb}</ul>" if amb else "")
            + (f"<h2>Suggested extra scenarios (not in the rules, not executed)</h2><ul>{prop}</ul>" if prop else ""))


def coverage(data, scs):
    reqs = data.get("requirements", [])
    by_req = {}
    for s in scs:
        for r in s.get("refs", []):
            by_req.setdefault(r, []).append(s)
    rows = []
    for r in reqs:
        linked = by_req.get(r["id"], [])
        if not linked:
            continue
        st = ("FAILING" if any(s.get("status") == "FAIL" for s in linked) else
              "VERIFIED" if all(s.get("status") in ("PASS", "NOT APPLICABLE") for s in linked) else "PARTIAL")
        rows.append(f"<tr><td><b>{e(r['id'])}</b></td><td dir='auto'>{e(r.get('text'))}</td><td><code>{e(r.get('source_file'))}</code></td>"
                    f"<td>{e(', '.join(s['id'] for s in linked))}</td><td>{e(st)}</td></tr>")
    return (f"<h2>Rule coverage</h2><table><thead><tr><th>Rule</th><th>Text</th><th>Source</th><th>Scenarios</th><th>State</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>") if rows else ""


def status_legend():
    return ("<details><summary class='small'>Status definitions</summary><table>"
            + "".join(f"<tr><td>{status_badge(k)}</td><td class='small'>{e(v)}</td></tr>" for k, v in STATUS_HELP.items())
            + "</table></details>")


def cycle_blockers_html(scs):
    cbs = [s for s in scs if s.get("cycle_blocker") and s.get("status") in ("FAIL", "BLOCKED")]
    cbs.sort(key=lambda s: (SEV_ORDER.get(s.get("severity"), 9), s["id"]))
    if not cbs:
        return '<div class="cbbox"><b>No confirmed cycle blockers.</b></div>'
    rows = "".join(
        f"<tr><td><b>{e(s['id'])}</b></td><td>{e(s.get('suite'))}</td><td dir='auto'>{e(s.get('title'))}</td><td>{e(s.get('owner'))}</td>"
        f"<td dir='auto'>{e(s.get('impact'))}</td><td><code>{e(api_short(s))}</code></td></tr>" for s in cbs)
    return (f'<div class="cbbox"><b>Cycle blockers ({len(cbs)}) — what stops acceptance</b>'
            f'<table><thead><tr><th>ID</th><th>Suite</th><th>Problem</th><th>Owner</th><th>Impact</th><th>Key evidence</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')


def suite_body(name, scs):
    fails = sorted([s for s in scs if s.get("status") == "FAIL"], key=lambda s: (SEV_ORDER.get(s.get("severity"), 9), s["id"]))
    blocked = [s for s in scs if s.get("status") == "BLOCKED"]
    nme = [s for s in scs if s.get("status") == "NEEDS MORE EVIDENCE"]
    nt = [s for s in scs if s.get("status") in ("NOT TESTED", "NOT APPLICABLE", "NOT RUN")]
    owners = Counter(s.get("owner", "Unknown") for s in fails + blocked)
    owner_line = " · ".join(f"{o}: {owners[o]}" for o in OWNERS if owners[o]) or "—"
    nt_rows = "".join(
        f"<tr><td><b>{e(s['id'])}</b></td><td dir='auto'>{e(s.get('title'))}</td><td>{status_badge(s.get('status'))}</td>"
        f"<td>{'Yes' if s.get('device_executed') else 'No' if 'device_executed' in s else '-'}</td>"
        f"<td dir='auto'>{e(reason_of(s) or s.get('actual'))}</td>"
        f"<td>{e(s.get('original_status', '')) if s.get('original_status') != s.get('status') else ''}</td></tr>" for s in nt)
    allrows = "".join(
        f"<tr><td><b>{e(s['id'])}</b></td><td dir='auto'>{e(s.get('title'))}</td><td>{e(', '.join(s.get('refs', [])))}</td>"
        f"<td>{status_badge(s.get('status', 'NOT RUN'))}</td><td>{e(s.get('owner', '') if s.get('status') != 'PASS' else '')}</td>"
        f"<td>{'Yes' if s.get('device_executed') else 'No' if 'device_executed' in s else '-'}</td>"
        f"<td>{e(', '.join(s.get('defect_ids', [])))}</td><td dir='auto'>{e(s.get('actual'))}</td></tr>" for s in scs)
    return (f"<h2>Summary</h2>{metrics_html(scs)}{status_legend()}{cycle_blockers_html(scs)}"
            f"<p class='muted'>Failed / blocked by owner: {e(owner_line)}</p>"
            + (f"<h2>Failed scenarios ({len(fails)})</h2>" + "".join(card(s, "defect") for s in fails) if fails else "")
            + (f"<h2>Blocked ({len(blocked)})</h2>" + "".join(card(s, "blocked") for s in blocked) if blocked else "")
            + (f"<h2>Needs more evidence ({len(nme)})</h2>" + "".join(card(s, "nme") for s in nme) if nme else "")
            + (f"<h2>Not tested / not applicable / not run ({len(nt)})</h2><table><thead><tr><th>ID</th><th>Scenario</th><th>Status</th>"
               f"<th>On device</th><th>Reason</th><th>Original status</th></tr></thead><tbody>{nt_rows}</tbody></table>" if nt else "")
            + f"<h2>All scenarios</h2><table><thead><tr><th>ID</th><th>Scenario</th><th>Rules</th><th>Result</th><th>Owner</th>"
              f"<th>On device</th><th>Defect</th><th>Actual</th></tr></thead><tbody>{allrows}</tbody></table>")


CSS = """
:root{--ink:#1d2433;--muted:#6b7385;--line:#e4e7ee;--bg:#f6f7fa;--pass:#1f8a4c;--fail:#c4372d;--blocked:#c27c0e;--nme:#6a4fb3;--nt:#2c7a8c;--accent:#2f5bd3}
*{box-sizing:border-box}body{margin:0;font:14px/1.55 "Segoe UI",Tahoma,Arial,sans-serif;color:var(--ink);background:var(--bg)}
.wrap{max-width:1100px;margin:0 auto;padding:28px 20px}
header{background:#fff;border:1px solid var(--line);border-radius:12px;padding:22px;margin-bottom:18px}
h1{margin:0 0 4px;font-size:22px}h2{font-size:17px;margin:26px 0 10px}
.sub,.muted{color:var(--muted)}.small{font-size:12px}
.kv{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:6px 18px;margin-top:12px;font-size:13px}
.kv b{color:var(--muted);font-weight:500;margin-right:6px}
.tiles7{display:grid;grid-template-columns:repeat(7,1fr);gap:8px}
.tile{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px}
.tile .n{font-size:22px;font-weight:700}.tile .l{color:var(--muted);font-size:10px;text-transform:uppercase}
.n.pass{color:var(--pass)}.n.fail{color:var(--fail)}.n.blocked{color:var(--blocked)}.n.nme{color:var(--nme)}
.mt{margin-top:10px}
.cbbox{background:#fff;border:2px solid var(--fail);border-radius:12px;padding:14px 16px;margin:12px 0 18px}
.vok,.vwarn,.vbad{border-radius:10px;padding:10px 14px;margin:0 0 14px}
.vok{background:#e3f4ea;border:1px solid var(--pass)}.vwarn{background:#fff4d6;border:1px solid #e9c46a}.vbad{background:#fbe6e4;border:2px solid var(--fail)}
table{width:100%;border-collapse:collapse;background:#fff}th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:11px;color:var(--muted);text-transform:uppercase}td.fail{color:var(--fail);font-weight:700}
.b{display:inline-block;padding:1px 8px;border-radius:999px;font-size:11px;font-weight:600;white-space:nowrap}
.b-pass{background:#e3f4ea;color:var(--pass)}.b-fail{background:#fbe6e4;color:var(--fail)}.b-blocked{background:#fdf1dc;color:var(--blocked)}
.b-nme{background:#ece6fa;color:var(--nme)}.b-nt{background:#dff1f4;color:var(--nt)}.b-na{background:#eef0f4;color:#4a5263}
.b-muted{background:#eef0f4;color:var(--muted)}.b-owner{background:#e7edfc;color:var(--accent)}
.b-cb{background:var(--fail);color:#fff}.b-sev-critical{background:var(--fail);color:#fff}.b-sev-major{background:#fbe6e4;color:var(--fail)}.b-sev-minor{background:#eef0f4;color:var(--muted)}
[class^=card-]{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin-bottom:12px}
.card-defect{border-left:4px solid var(--fail)}.card-blocked{border-left:4px solid var(--blocked)}.card-nme{border-left:4px solid var(--nme)}
.gap{background:#fff4d6;border:1px solid #e9c46a;color:#7a5600;border-radius:6px;padding:4px 8px;font-size:12px;margin:6px 0}
.dh{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}.meta{color:var(--muted);font-size:12px;margin:2px 0 6px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:12px}.lbl{font-size:11px;color:var(--muted);text-transform:uppercase;margin-top:8px}
.api{background:var(--bg);border-radius:8px;padding:8px 10px;margin:6px 0}.apih code.path{font-weight:600}
.st{font-weight:700;margin:0 6px}.st.fail{color:var(--fail)}.st.warn{color:var(--blocked)}.st.ok{color:var(--pass)}
pre{background:#fff;border:1px solid var(--line);border-radius:6px;padding:8px;white-space:pre-wrap;font:12px Consolas,monospace;margin:6px 0 0}
.shots{display:flex;gap:10px;flex-wrap:wrap}.shots img{max-height:380px;max-width:220px;border:1px solid var(--line);border-radius:8px}
figure{margin:0}figcaption{font-size:11px;color:var(--muted);max-width:220px;word-break:break-all}
code{font:12px Consolas,monospace;word-break:break-all}p{margin:3px 0}ul,ol{margin:4px 0;padding-left:20px}details{margin:8px 0}
@media(max-width:800px){.tiles7{grid-template-columns:repeat(3,1fr)}.grid2{grid-template-columns:1fr}table{display:block;overflow-x:auto}}
@media print{body{background:#fff}[class^=card-],tr{break-inside:avoid}}
"""


def page(title, run, body, findings, link=True):
    src = run.get("sources", {})
    srcs = "".join(f"<div><b>{e(k)}</b><code>{e(', '.join(v) if isinstance(v, list) else v)}</code></div>"
                   for k, v in src.items())
    kv = [("App", run.get("app")), ("Build", run.get("build")), ("Device", run.get("device")),
          ("Environment", run.get("environment")), ("Tenant", run.get("tenant")), ("Account", run.get("account")),
          ("Run window", run.get("run_window") or run.get("date")), ("Start-of-run data", run.get("baseline_status")),
          ("Executed by", run.get("tester"))]
    kvh = "".join(f"<div><b>{e(k)}</b><span dir='auto'>{e(v if v else 'Not captured')}</span></div>" for k, v in kv)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title><style>{CSS}</style></head>
<body><div class="wrap"><header><h1>{e(title)}</h1>
<div class="sub">Rule-driven QA · Claude (reasoning) + ARTEMIS via artemis-adb (device observation and actions) · every result traced to a business rule</div>
<div class="kv">{kvh}{srcs}</div></header>
{validation_banner(findings, link) if link else ''}
{body}</div></body></html>"""


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    results_dir = os.path.dirname(os.path.abspath(sys.argv[1]))
    BASE_DIRS[:] = [os.getcwd(), results_dir, os.path.dirname(results_dir)]
    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f)
    out_dir = sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    run = data.get("run", {})
    findings = validate(data, results_dir)
    with open(os.path.join(out_dir, "validation.json"), "w", encoding="utf-8") as f:
        json.dump(findings, f, ensure_ascii=False, indent=2)

    suites = OrderedDict()
    for s in data.get("scenarios", []):
        suites.setdefault(s.get("suite", "General"), []).append(s)
    rows = []
    for name, scs in suites.items():
        fn = f"{slug(name)}.html"
        body = (suite_body(name, scs) + defects_html(data, name) + observations_html(data, name)
                + side_effects_html(run) + limitations_html(run) + preflight_html(run) + extras(data, name) + coverage(data, scs))
        with open(os.path.join(out_dir, fn), "w", encoding="utf-8") as f:
            f.write(page(f"{run.get('app', '')} — {name} test report", run, body, findings))
        m = metrics(scs)
        c = m["counts"]
        ncb = sum(1 for s in scs if s.get("cycle_blocker") and s.get("status") in ("FAIL", "BLOCKED"))
        verdict = ("Not accepted" if ncb else "Accepted" if c["PASS"] + c["NOT APPLICABLE"] == len(scs)
                   else "Pending evidence" if c["NEEDS MORE EVIDENCE"] or c["NOT RUN"] or c["NOT TESTED"] else "Accepted with notes")
        rows.append(f"<tr><td><a href='{fn}'><b>{e(name)}</b></a></td><td>{m['total']}</td><td>{c['PASS']}</td><td>{c['FAIL']}</td>"
                    f"<td>{c['BLOCKED']}</td><td>{c['NEEDS MORE EVIDENCE']}</td><td>{c['NOT TESTED']}</td><td>{c['NOT APPLICABLE']}</td>"
                    f"<td>{c['NOT RUN']}</td><td>{m['coverage']:.0f}%</td><td>{m['pass_rate']:.0f}%</td><td><b>{ncb}</b></td><td>{e(verdict)}</td></tr>")
        print(f"Suite report: {os.path.join(out_dir, fn)}")

    all_s = data.get("scenarios", [])
    body = (validation_html(findings)
            + f"<h2>Overall</h2>{metrics_html(all_s)}{status_legend()}{cycle_blockers_html(all_s)}"
            + "<h2>Scenario suites</h2><table><thead><tr><th>Suite</th><th>Total</th><th>Pass</th><th>Fail</th><th>Blocked</th>"
              "<th>Needs evidence</th><th>Not tested</th><th>N/A</th><th>Not run</th><th>Coverage</th><th>Pass rate</th>"
              f"<th>Cycle blockers</th><th>Verdict</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
            + defects_html(data) + side_effects_html(run) + limitations_html(run) + observations_html(data)
            + preflight_html(run) + extras(data) + revision_html(data) + evidence_index_html(data, results_dir))
    with open(os.path.join(out_dir, "summary.html"), "w", encoding="utf-8") as f:
        f.write(page(f"{run.get('app', '')} — QA summary", run, body, findings, link=False))
    print(f"Summary report: {os.path.join(out_dir, 'summary.html')}")

    errs = [x for x in findings if x["level"] == "ERROR"]
    warns = [x for x in findings if x["level"] == "WARNING"]
    for x in findings:
        print(f"{x['level']}: [{x['where']}] {x['message']}")
    print(f"VALIDATION: {'FAILED' if errs else 'PASSED'} - {len(errs)} error(s), {len(warns)} warning(s)")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
