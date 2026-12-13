#!/usr/bin/env python3
"""Separate performance report of a QA run (stage 21), built only from timings the run already captured.

Usage (from the project root; add --app <app> in a monorepo):
  python -I -B -X utf8 <skill>/scripts/build_perf_report.py <QA_DIR> --authorized-by "<who>" [--out-dir DIR]

Reads (read-only) <QA_DIR>/evidence/*/api.json and, for titles, results.json. Makes no API call and runs no
device command. Writes <out-dir>/perf.json (schemas/perf.schema.json) and perf-report.html (default
<QA_DIR>/perf). The QA report scripts never read perf/, and this report holds no QA verdicts.
Classes, per call (`ms` from the capture): FAST <= 2000 ms; MEDIUM > 2000 and <= 5000 ms; SLOW > 5000 ms;
NOT MEASURED when the capture has no timing. Navigation and screen-load times are NOT MEASURED: the run
has no reliable source for them, and none is invented.
Exit codes: 0 written | 2 input problem (nothing written).
"""
import argparse
import glob
import html
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_profile  # noqa: E402

PERF_VERSION = '1'
FAST_MAX, MEDIUM_MAX = 2000, 5000
CLASSES = ('FAST', 'MEDIUM', 'SLOW', 'NOT MEASURED')


def classify(ms):
    if not isinstance(ms, (int, float)) or isinstance(ms, bool) or ms < 0:
        return 'NOT MEASURED'
    return 'FAST' if ms <= FAST_MAX else 'MEDIUM' if ms <= MEDIUM_MAX else 'SLOW'


def collect(qa_dir):
    calls = []
    for path in sorted(glob.glob(os.path.join(qa_dir, 'evidence', '*', 'api.json'))):
        owner = os.path.basename(os.path.dirname(path))
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        for n, c in enumerate(data.get('calls', []) if isinstance(data, dict) else data, 1):
            ms = c.get('ms')
            calls.append({'capture': owner, 'n': n, 'method': c.get('method'), 'host': c.get('host'),
                          'path': (c.get('path') or '').split('?')[0], 'status': c.get('status'),
                          'ms': ms if classify(ms) != 'NOT MEASURED' else None, 'class': classify(ms)})
    return calls


def endpoints(calls):
    groups = {}
    for c in calls:
        groups.setdefault((c['method'], c['host'], c['path']), []).append(c)
    out = []
    for (method, host, path), cs in sorted(groups.items(), key=lambda kv: (kv[0][2] or '', kv[0][0] or '', kv[0][1] or '')):
        ms = [c['ms'] for c in cs if c['ms'] is not None]
        out.append({'method': method, 'host': host, 'path': path, 'calls': len(cs), 'measured': len(ms),
                    'min_ms': min(ms) if ms else None, 'median_ms': statistics.median(ms) if ms else None,
                    'max_ms': max(ms) if ms else None, 'class_of_max': classify(max(ms)) if ms else 'NOT MEASURED',
                    'captures': sorted({c['capture'] for c in cs})})
    return out


def build(qa_dir, authorized_by, title):
    calls = collect(qa_dir)
    eps = endpoints(calls)
    counts = {k: sum(c['class'] == k for c in calls) for k in CLASSES}
    return {'perf_version': PERF_VERSION, 'run': os.path.basename(os.path.normpath(qa_dir)), 'app': title,
            'authorized_by': authorized_by,
            'thresholds_ms': {'FAST': f'<= {FAST_MAX}', 'MEDIUM': f'> {FAST_MAX} and <= {MEDIUM_MAX}', 'SLOW': f'> {MEDIUM_MAX}'},
            'summary': {'calls': len(calls), 'endpoints': len(eps), **counts},
            'not_measured': [{'item': 'Navigation time between screens', 'reason': 'no timing source in the run; nothing is estimated'},
                             {'item': 'Screen load / render time', 'reason': 'no timing source in the run; nothing is estimated'}],
            'endpoints': eps, 'calls': calls}


def to_html(rep):
    e = lambda x: html.escape('' if x is None else str(x))  # noqa: E731
    s = rep['summary']
    rows = ''.join(f'<tr><td>{e(p["method"])}</td><td><code>{e(p["path"])}</code><br><span class="m">{e(p["host"])}</span></td>'
                   f'<td>{p["calls"]}</td><td>{p["measured"]}</td><td>{e(p["min_ms"])}</td><td>{e(p["median_ms"])}</td>'
                   f'<td>{e(p["max_ms"])}</td><td class="{p["class_of_max"].replace(" ", "-")}">{e(p["class_of_max"])}</td>'
                   f'<td>{e(", ".join(p["captures"]))}</td></tr>' for p in rep['endpoints'])
    slow = ''.join(f'<tr><td>{e(c["capture"])} #{c["n"]}</td><td>{e(c["method"])}</td><td><code>{e(c["path"])}</code></td>'
                   f'<td>{e(c["status"])}</td><td>{e(c["ms"])}</td><td class="{c["class"]}">{c["class"]}</td></tr>'
                   for c in sorted(rep['calls'], key=lambda c: -(c['ms'] or 0)) if c['class'] in ('SLOW', 'MEDIUM'))
    nm = ''.join(f'<li>{e(x["item"])}: NOT MEASURED ({e(x["reason"])})</li>' for x in rep['not_measured'])
    th = rep['thresholds_ms']
    return f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Performance - {e(rep["app"])} - {e(rep["run"])}</title>
<style>:root{{--bg:#fff;--fg:#1a1a1a;--mut:#666;--line:#ddd;--fast:#1b7f3b;--med:#9a6700;--slow:#c62828}}
@media (prefers-color-scheme:dark){{:root{{--bg:#141414;--fg:#eee;--mut:#aaa;--line:#333;--fast:#5cc97a;--med:#e0b340;--slow:#ff7a7a}}}}
body{{background:var(--bg);color:var(--fg);font:14px/1.5 system-ui,sans-serif;margin:0;padding:16px;max-width:1200px}}
table{{border-collapse:collapse;width:100%;margin:8px 0 20px}}th,td{{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}}
.m{{color:var(--mut);font-size:12px}}.FAST{{color:var(--fast)}}.MEDIUM{{color:var(--med)}}.SLOW{{color:var(--slow);font-weight:600}}.NOT-MEASURED{{color:var(--mut)}}
.wrap{{overflow-x:auto}}</style></head><body>
<h1>Performance report - {e(rep["app"])}</h1>
<p class="m">Run {e(rep["run"])}. Separate from the QA report; no QA verdicts here. Built from the API timings the run already captured
(no extra calls, no device commands). Authorized by {e(rep["authorized_by"])}.</p>
<p>Thresholds: FAST {e(th["FAST"])} ms, MEDIUM {e(th["MEDIUM"])} ms, SLOW {e(th["SLOW"])} ms; no timing = NOT MEASURED.</p>
<p><b>{s["calls"]}</b> calls on <b>{s["endpoints"]}</b> endpoints: <span class="FAST">FAST {s["FAST"]}</span>,
<span class="MEDIUM">MEDIUM {s["MEDIUM"]}</span>, <span class="SLOW">SLOW {s["SLOW"]}</span>, NOT MEASURED {s["NOT MEASURED"]}.</p>
<h2>Not measured</h2><ul>{nm}</ul>
<h2>Slow and medium calls</h2><div class="wrap"><table><tr><th>Capture</th><th>Method</th><th>Path</th><th>Status</th><th>ms</th><th>Class</th></tr>
{slow or '<tr><td colspan="6">none</td></tr>'}</table></div>
<h2>Endpoints</h2><div class="wrap"><table><tr><th>Method</th><th>Path</th><th>Calls</th><th>Timed</th><th>Min ms</th><th>Median ms</th><th>Max ms</th><th>Class of max</th><th>Captures</th></tr>
{rows or '<tr><td colspan="9">no captured calls</td></tr>'}</table></div></body></html>
'''


def main(argv=None):
    ap = argparse.ArgumentParser(description='Separate performance report from captured API timings')
    ap.add_argument('qa_dir')
    ap.add_argument('--authorized-by', required=True, help='who authorized the performance report')
    ap.add_argument('--out-dir')
    qa_profile.add_profile_args(ap)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        profile = qa_profile.profile_from_args(a)
    except qa_profile.ProfileError as e:
        print('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in e.problems), file=sys.stderr)
        return 2
    if not a.authorized_by.strip():
        print('ERROR: --authorized-by must name who authorized the performance report', file=sys.stderr)
        return 2
    if not os.path.isfile(os.path.join(a.qa_dir, 'run_env.json')):
        print(f'ERROR: {a.qa_dir} is not a run folder (no run_env.json)', file=sys.stderr)
        return 2
    try:
        rep = build(a.qa_dir, a.authorized_by.strip(), profile['project']['display_name'])
    except (OSError, json.JSONDecodeError) as e:
        print(f'ERROR: cannot read a capture: {e}', file=sys.stderr)
        return 2
    out = a.out_dir or os.path.join(a.qa_dir, 'perf')
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'perf.json'), 'w', encoding='utf-8') as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)
        f.write('\n')
    with open(os.path.join(out, 'perf-report.html'), 'w', encoding='utf-8') as f:
        f.write(to_html(rep))
    s = rep['summary']
    print(f'{s["calls"]} calls, {s["endpoints"]} endpoints: FAST {s["FAST"]}, MEDIUM {s["MEDIUM"]}, SLOW {s["SLOW"]}, '
          f'NOT MEASURED {s["NOT MEASURED"]}; navigation and screen load NOT MEASURED')
    print(f'report: {os.path.join(out, "perf-report.html")}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
