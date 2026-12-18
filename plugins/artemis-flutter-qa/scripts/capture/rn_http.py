#!/usr/bin/env python3
"""Capture adapter: parse the ARTEMIS HTTP logger of a React Native app (logcat) into redacted API evidence.

The app prints its calls with react-native/artemisHttpLogger.js (debug builds), one record cut into
`ARTEMIS_HTTP|v1|<id>|<part>|<parts>|<text>` lines. This adapter joins the parts, redacts the record and writes the
same evidence files as the Flutter adapter (pretty_dio.py), so every report script works unchanged.

Usage (from the project root):
  adb logcat -d -v time | python -I -B -X utf8 <skill>/scripts/capture/rn_http.py --stdin --out <QA_DIR>/evidence/<TC> [--app <app>]
  python -I -B -X utf8 <skill>/scripts/capture/rn_http.py --file saved_log.txt --out <dir> [--profile PATH]
Normally called through collect_api_log.py, which never writes raw logcat to disk.

Writes:
  <out>/api.json   {"calls": [...], "app_errors": [...]}; each call: method, url, host, path, status, ms,
                   accept_language, headers (only the profile's capture.keep_headers), request_body,
                   response_body (redacted; JSON bodies pretty-printed), plus error and cut notes
  <out>/api.log    the same calls as readable, redacted text
App errors: lines the logger marks ARTEMIS_ERR and error lines of the ReactNativeJS tag (E/ReactNativeJS).
Secrets are removed before anything is written (scripts/redact.py). Raw logcat is never saved.
Exit: 0 parsed | 2 usage or profile problem (nothing written).
"""
import argparse
import json
import os
import re
import sys
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import qa_profile  # noqa: E402
import redact  # noqa: E402
from capture import pretty_dio  # noqa: E402

PART_RE = re.compile(r"ARTEMIS_HTTP\|v1\|([A-Za-z0-9_-]{1,40})\|(\d{1,5})\|(\d{1,5})\|(.*)$")
ERR_RE = re.compile(r"ARTEMIS_ERR\|v1\|(.*)$")
RN_ERROR_RE = re.compile(r"\b[EF]/ReactNativeJS\s*(?:\(\s*\d+\))?\s*:\s?(.*)$")
NO_CALLS_HINT = ("Is installArtemisHttpLogger() called at the start of index.js in this debug build? "
                 "See react-native/README.md.")


def body(text, truncated):
    """Redacted body text. JSON is redacted by key and pretty-printed; anything else line by line."""
    if text is None or text == "":
        return None
    try:
        data = json.loads(text) if isinstance(text, str) else text
        out = json.dumps(redact.redact_json(data), ensure_ascii=False, indent=4) \
            if isinstance(data, (dict, list)) else redact.redact_text(str(text))
    except ValueError:
        out = "\n".join(redact.redact_body(str(text).split("\n")))
    if truncated:
        out += "\n[cut by the app logger: the body was longer than its maxBody setting]"
    return out


def to_call(rec, keep_headers):
    url = redact.redact_text(str(rec.get("url") or ""))
    parts = urlsplit(url)
    headers = {k.lower(): str(v) for k, v in (rec.get("requestHeaders") or {}).items() if isinstance(k, str)}
    kept = redact.redact_headers({k: v for k, v in headers.items() if k in keep_headers})
    status = rec.get("status")
    call = {
        "method": str(rec.get("method") or "").upper() or None,
        "url": url,
        "host": parts.hostname or "",
        "path": parts.path or "/",
        "status": status if isinstance(status, int) else None,
        "ms": rec.get("ms") if isinstance(rec.get("ms"), int) else None,
        "accept_language": headers.get("accept-language"),
        "headers": kept,
        "request_body": body(rec.get("requestBody"), rec.get("requestBodyTruncated")),
        "response_body": body(rec.get("responseBody"), rec.get("responseBodyTruncated")),
    }
    if rec.get("error"):
        call["error"] = redact.redact_text(str(rec["error"]))[:200]
    return call


def parse(lines, keep_headers):
    """Return (calls, app_errors, problems). problems: records with missing or unreadable parts."""
    keep = {h.lower() for h in keep_headers}
    pending, order, errors, problems = {}, [], [], []
    for line in lines:
        line = line.rstrip("\r\n")
        m = PART_RE.search(line)
        if m:
            cid, i, n, text = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
            if cid not in pending:
                pending[cid] = {"n": n, "parts": {}}
                order.append(cid)
            pending[cid]["parts"][i] = text
            continue
        m = ERR_RE.search(line) or RN_ERROR_RE.search(line)
        if m and m.group(1).strip():
            msg = redact.redact_text(m.group(1).strip())[:300]
            if msg not in errors:
                errors.append(msg)
    calls = []
    for cid in order:
        rec = pending[cid]
        if sorted(rec["parts"]) != list(range(1, rec["n"] + 1)):
            problems.append(f"call {cid}: {len(rec['parts'])} of {rec['n']} log parts found (log buffer overflow?)")
            continue
        try:
            data = json.loads("".join(rec["parts"][i] for i in range(1, rec["n"] + 1)))
        except ValueError:
            problems.append(f"call {cid}: record is not readable")
            continue
        calls.append(to_call(data, keep))
    return calls, errors, problems


def run(lines, out_dir, profile):
    calls, errors, problems = parse(lines, profile["capture"].get("keep_headers", []))
    pretty_dio.write_evidence(out_dir, calls, errors, "app_errors")
    text = pretty_dio.summary(calls, errors, profile, "app_errors", NO_CALLS_HINT)
    text += [f"WARNING: {p}" for p in problems]
    return calls, errors, text


def main(argv=None):
    ap = argparse.ArgumentParser(description="React Native (ARTEMIS HTTP logger) capture adapter")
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
