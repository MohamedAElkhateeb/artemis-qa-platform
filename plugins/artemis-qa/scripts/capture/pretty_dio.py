#!/usr/bin/env python3
"""Capture adapter: parse PrettyDioLogger output (logcat) into redacted API evidence.

Usage (from the project root):
  adb logcat -d -v time | python -I -B -X utf8 <skill>/scripts/capture/pretty_dio.py --stdin --out <QA_DIR>/evidence/<TC> [--app <app>]
  python -I -B -X utf8 <skill>/scripts/capture/pretty_dio.py --file saved_log.txt --out <dir> [--profile PATH]
Normally called through collect_api_log.py, which never writes raw logcat to disk.

Writes:
  <out>/api.json   one object per call: method, url, host, path, status, ms, accept_language,
                   headers (only the profile's capture.keep_headers), request_body, response_body
                   (full, redacted), plus flutter_errors
  <out>/api.log    the same calls as readable, redacted text
Prints a compact summary (one row per call, plus Flutter errors) and host warnings classified with
the profile (rule R): production -> STOP line; unknown host -> UNKNOWN HOST line.

Secrets are removed before anything is written (rules: scripts/redact.py), from bodies, kept headers, URLs
and errors, including values the logger wrapped over several lines. Raw logcat is never saved.
Exit: 0 parsed | 2 usage or profile problem (nothing written).
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import qa_profile  # noqa: E402
import redact  # noqa: E402

PREFIX_RE = re.compile(r"^.*?\b[IWEDV][/ ]?flutter\s*(\(\s*\d+\))?\s*:\s?")
TS_RE = re.compile(r"^\d{1,2}:\d{2}:\d{2}\.\d{3}\s?")
REQ_RE = re.compile("╔╣" + r"\s*Request\s*" + "║" + r"\s*([A-Z]+)")
RES_RE = re.compile("╔╣" + r"\s*(Response|DioError|DioException)\s*" + "║" + r"(?:\s*([A-Z]+)\s*" + "║"
                    + r")?\s*Status:\s*(\d+)?[^" + "║" + r"]*(?:" + "║" + r"\s*Time:\s*(\d+)\s*ms)?")
URL_RE = re.compile(r"(https?://\S+)")
SECTION_RE = re.compile("^╔" + r"\s*(Headers|Body|Extras|Query Parameters|Body\s*)", re.I)
ERR_RE = re.compile(r"(FlutterError|Unhandled Exception|is not a subtype|RangeError|Bad state|E/flutter)")
BOX = ("║", "╟", "╚", "╔")      # the frame characters PrettyDioLogger prints
TOP, SIDE, BOTTOM = "╔", "║", "╚"

def clean(line):
    line = line.rstrip("\r\n")
    line = PREFIX_RE.sub("", line, count=1)
    line = TS_RE.sub("", line, count=1)
    return line


def strip_box(line):
    s = line.lstrip()
    for ch in BOX:
        if s.startswith(ch):
            s = s[1:]
            break
    return s.rstrip()


def body_line(line):
    """(frame character, text) of a printed body line. Trailing spaces stay: a wrapped value may end in one."""
    s = line.lstrip()
    return (s[0], s[1:]) if s[:1] in BOX else ('', s)


def body_text(items):
    out = redact.redact_body([t for _, t in items], [f for f, _ in items])
    return "\n".join(x.rstrip() for x in out).strip() or None


def parse(lines, keep_headers):
    """Return (calls, flutter_errors). keep_headers: lower-case header names kept in evidence."""
    keep = {h.lower() for h in keep_headers}
    calls, pending, errors = [], [], []
    cur = None          # current block dict
    kind = None         # 'req' | 'res'
    section = None
    for raw in lines:
        line = clean(raw)
        if ERR_RE.search(raw) and TOP not in line and SIDE not in line:
            errors.append(redact.redact_text(line.strip())[:300])
        m = REQ_RE.search(line)
        if m:
            cur = {"method": m.group(1), "url": None, "headers": {}, "request_body": []}
            pending.append(cur)
            kind, section = "req", None
            continue
        m = RES_RE.search(line)
        if m:
            cur = {"method": m.group(2), "status": int(m.group(3)) if m.group(3) else 0,
                   "ms": int(m.group(4)) if m.group(4) else None, "url": None,
                   "response_body": [], "_type": m.group(1)}
            kind, section = "res", None
            calls.append(cur)
            continue
        if cur is None:
            continue
        if line.lstrip().startswith(BOTTOM):
            section = None
            continue
        sm = SECTION_RE.match(line.lstrip())
        if sm:
            section = sm.group(1).strip().lower()
            continue
        body = strip_box(line)
        if cur.get("url") is None:
            um = URL_RE.search(body)
            if um:
                cur["url"] = um.group(1)
                continue
        if kind == "req" and section == "headers":
            hm = re.match(r"\s*([A-Za-z0-9._\-]+)\s*:\s*(.*)$", body)
            if hm and hm.group(1).lower() in keep:
                cur["headers"][hm.group(1)] = hm.group(2).strip()
        elif kind == "req" and section and section.startswith("body"):
            cur["request_body"].append(body_line(line))
        elif kind == "res" and section and section.startswith("body"):
            cur["response_body"].append(body_line(line))

    # pair responses with requests (same URL, first unmatched)
    out = []
    for res in calls:
        req = next((r for r in pending if r.get("url") == res.get("url") and not r.get("_used")), None)
        if req:
            req["_used"] = True
        url = redact.redact_text(res.get("url")) or ""
        host = re.sub(r"^https?://([^/]+).*$", r"\1", url) if url else ""
        path = re.sub(r"^https?://[^/]+", "", url)
        out.append({
            "method": res.get("method") or (req or {}).get("method"),
            "url": url,
            "host": host,
            "path": path.split("?")[0],
            "status": res.get("status", 0),
            "ms": res.get("ms"),
            "accept_language": (req or {}).get("headers", {}).get("Accept-Language")
                               or (req or {}).get("headers", {}).get("accept-language"),
            "headers": redact.redact_headers((req or {}).get("headers")),
            "request_body": body_text((req or {}).get("request_body", [])),
            "response_body": body_text(res.get("response_body", [])),
        })
    # requests that never got a response
    for r in pending:
        if not r.get("_used"):
            url = redact.redact_text(r.get("url")) or ""
            out.append({"method": r["method"], "url": url,
                        "host": re.sub(r"^https?://([^/]+).*$", r"\1", url) if url else "",
                        "path": re.sub(r"^https?://[^/]+", "", url).split("?")[0],
                        "status": 0, "ms": None, "accept_language": r["headers"].get("Accept-Language"),
                        "headers": redact.redact_headers(r["headers"]), "request_body": body_text(r["request_body"]),
                        "response_body": None, "no_response": True})
    return out, errors


ERROR_LABELS = {"flutter_errors": ("Flutter errors", "FLUTTER ERR"), "app_errors": ("JS errors", "JS ERR")}


def write_evidence(out_dir, calls, errors, errors_key="flutter_errors"):
    """Shared by every capture adapter. errors_key: flutter_errors (Flutter) or app_errors (React Native)."""
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "api.json"), "w", encoding="utf-8") as f:
        json.dump({"calls": calls, errors_key: errors}, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "api.log"), "w", encoding="utf-8") as f:
        for i, c in enumerate(calls, 1):
            f.write(f"#{i} {c['method']} {c['url']}\n   status={c['status']} ms={c['ms']} "
                    f"Accept-Language={c['accept_language']}\n")
            if c.get("request_body"):
                f.write("   request:\n" + "\n".join("     " + l for l in c["request_body"].splitlines()) + "\n")
            if c.get("response_body"):
                f.write("   response:\n" + "\n".join("     " + l for l in c["response_body"].splitlines()) + "\n")
        for e in errors:
            f.write(f"{ERROR_LABELS[errors_key][1]}: {e}\n")


def host_warnings(hosts, profile):
    """Rule R. Production first (STOP), then unknown hosts (STOP and ask)."""
    prod_hits, unknown = [], []
    for h in hosts:
        kind, _ = qa_profile.classify_host(profile, h)
        if kind == "PRODUCTION":
            b = qa_profile.normalize_host(h).rstrip(".")
            prod_hits += [p for p in profile["environments"]["production_hosts"]
                          if (b == p or b.endswith("." + p)) and p not in prod_hits]
        elif kind == "UNKNOWN":
            unknown.append(h)
    lines = []
    if prod_hits:
        lines.append(f"STOP: production host {', '.join(prod_hits)} detected. Do not continue testing.")
    if unknown:
        lines.append(f"UNKNOWN HOST: {', '.join(unknown)} is not an environment in the profile. "
                     f"STOP and ask the user; do not guess.")
    return lines


def summary(calls, errors, profile, errors_key="flutter_errors",
            no_calls_hint="Is PrettyDioLogger active in this build (debug/test)?"):
    label, short = ERROR_LABELS[errors_key]
    hosts = sorted({c["host"] for c in calls if c["host"]})
    lines = [f"API calls: {len(calls)} | {label}: {len(errors)} | hosts: {', '.join(hosts) or '-'}"]
    lines += host_warnings(hosts, profile)
    if not calls:
        lines.append(f"WARNING: 0 API calls parsed. {no_calls_hint}")
    for i, c in enumerate(calls, 1):
        s = c["status"] or 0
        flag = "  <-- NO RESPONSE/NETWORK" if s == 0 else "  <-- SERVER ERROR" if s >= 500 else \
            "  <-- CLIENT ERROR" if s >= 400 else ""
        if c.get("response_body"):
            m = re.search(r'"success"\s*:\s*(true|false)', c["response_body"])
            if m and m.group(1) == "false" and not flag:
                flag = "  <-- success:false"
            if re.search(r'"result"\s*:\s*null', c["response_body"]) and not flag:
                flag = "  <-- result null"
            elif re.search(r'"data"\s*:\s*null', c["response_body"]) and not flag:
                flag = "  (data: null inside result)"
        lines.append(f"{i:>2}. {c['method'] or '?':<6} {c['path'][:60]:<60} {s:<4} {c['ms'] or '-':>6}ms "
                     f"lang={c['accept_language'] or '-'}{flag}")
    lines += [f"{short}: {e}" for e in errors[:5]]
    return lines


def run(lines, out_dir, profile):
    calls, errors = parse(lines, profile["capture"].get("keep_headers", []))
    write_evidence(out_dir, calls, errors)
    return calls, errors, summary(calls, errors, profile)


def main(argv=None):
    ap = argparse.ArgumentParser(description="PrettyDioLogger capture adapter")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--stdin", action="store_true")
    g.add_argument("--file")
    ap.add_argument("--out", required=True)
    qa_profile.add_profile_args(ap)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        profile = qa_profile.profile_from_args(a)
    except qa_profile.ProfileError as e:
        print("ERROR: project profile problem; nothing was written:")
        for p in e.problems:
            print(f"  - {p}")
        return 2
    if a.stdin:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        lines = sys.stdin.readlines()
    else:
        with open(a.file, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    _, _, text = run(lines, a.out, profile)
    print("\n".join(text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
