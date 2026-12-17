#!/usr/bin/env python3
"""Open only the API call that matters (stage 17, T7) from a parsed capture (api.json written by the capture adapter).

Usage:
  python -I -B -X utf8 <skill>/scripts/api_query.py <api.json | evidence folder> [filters] [--show N] [--max-body CHARS]
Filters: --path SUBSTRING, --method GET, --status 500, --failed (status >= 400 or success:false), --slow MS
Without --show: one summary line per matching call (number, method, status, ms, host, path).
--show N: that call in full - URL, kept headers, request body and response body (bodies cut at --max-body, default
4000 characters; the cut is stated). Captures are redacted by the adapter, and again here for captures of older versions; the file is only read.
Exit codes: 0 found | 1 no matching call | 2 file problem.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redact  # noqa: E402


def load(path):
    if os.path.isdir(path):
        path = os.path.join(path, 'api.json')
    with open(path, encoding='utf-8') as f:
        data = redact.redact_capture(json.load(f))
    return data.get('calls', []) if isinstance(data, dict) else data


def failed(c):
    body = c.get('response_body') or ''
    return (c.get('status') or 0) >= 400 or '"success": false' in body.replace('"success":false', '"success": false')


def matches(c, a):
    return ((not a.path or a.path.lower() in (c.get('path') or '').lower())
            and (not a.method or (c.get('method') or '').upper() == a.method.upper())
            and (a.status is None or c.get('status') == a.status)
            and (not a.failed or failed(c))
            and (a.slow is None or (c.get('ms') or 0) >= a.slow))


def cut(text, n):
    if text is None:
        return '(none)'
    text = text if isinstance(text, str) else json.dumps(text, ensure_ascii=False, indent=1)
    return text if len(text) <= n else text[:n] + f'\n... [cut: {len(text) - n} more characters; use --max-body]'


def main(argv=None):
    ap = argparse.ArgumentParser(description='Query a parsed API capture')
    ap.add_argument('capture')
    ap.add_argument('--path')
    ap.add_argument('--method')
    ap.add_argument('--status', type=int)
    ap.add_argument('--failed', action='store_true')
    ap.add_argument('--slow', type=int, metavar='MS')
    ap.add_argument('--show', type=int, metavar='N')
    ap.add_argument('--max-body', type=int, default=4000)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        calls = load(a.capture)
    except (OSError, json.JSONDecodeError) as e:
        print(f'ERROR: cannot read the capture: {e}', file=sys.stderr)
        return 2
    if a.show is not None:
        if not 1 <= a.show <= len(calls):
            print(f'no call {a.show} (the capture has {len(calls)})')
            return 1
        c = calls[a.show - 1]
        print(f'#{a.show} {c.get("method")} {c.get("status")} {c.get("ms")} ms\nURL: {c.get("url")}')
        for k, v in (c.get('headers') or {}).items():
            print(f'  {k}: {v}')
        print('Request body:\n' + cut(c.get('request_body'), a.max_body))
        print('Response body:\n' + cut(c.get('response_body'), a.max_body))
        return 0
    hits = [(i, c) for i, c in enumerate(calls, 1) if matches(c, a)]
    for i, c in hits:
        print(f'#{i} {c.get("method")} {c.get("status")} {c.get("ms")} ms {c.get("host")} {c.get("path")}'
              + (' FAILED' if failed(c) else ''))
    print(f'{len(hits)} of {len(calls)} call(s) match')
    return 0 if hits else 1


if __name__ == '__main__':
    sys.exit(main())
