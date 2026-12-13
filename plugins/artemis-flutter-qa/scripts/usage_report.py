"""Token usage from Claude Code session transcripts (references/12-token-efficiency.md).

Reads the main session transcript and, separately, each subagent transcript. Reports
transcript-visible usage only:

- one request per distinct `message.id` (a message repeated on several lines is counted once);
- uncached input, cache read, cache creation and output come from the top-level `usage` keys;
- total processed input = uncached + cache read + cache creation; total = that + output;
- `cache_creation.*`, `output_tokens_details.*` and `iterations` are never added on top; a request
  with more than one iteration is listed and flagged, its iterations are not summed;
- the output-size proxy (bytes) is reported apart and never called tokens.

Usage:
  usage_report.py <main.jsonl> [--subagents-dir DIR | --no-subagents]
                  [--since ISO] [--until ISO] [--out FILE.json]

Without --subagents-dir, `<main without .jsonl>/subagents/*.jsonl` is used when it exists.
--since / --until keep only requests whose timestamp lies in [since, until) (a stage window).
Exit codes: 0 report produced; 2 input problem (missing file, nothing readable).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

KEYS = ('input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens', 'output_tokens')
LABELS = {
    'input_tokens': 'uncached_input',
    'cache_read_input_tokens': 'cache_read_input',
    'cache_creation_input_tokens': 'cache_creation_input',
    'output_tokens': 'output',
}


def _int(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else 0


def _totals(rows: list[dict]) -> dict:
    t = {label: sum(r[label] for r in rows) for label in LABELS.values()}
    t['total_processed_input'] = t['uncached_input'] + t['cache_read_input'] + t['cache_creation_input']
    t['total'] = t['total_processed_input'] + t['output']
    t['requests'] = len(rows)
    return t


def parse_ts(value: str | None) -> datetime | None:
    """ISO-8601 to an aware datetime (no zone = UTC); None when missing or unreadable."""
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _in_window(ts: str | None, since: datetime | None, until: datetime | None) -> bool:
    if since is None and until is None:
        return True
    t = parse_ts(ts)
    if t is None:
        return False
    if since is not None and t < since:
        return False
    if until is not None and t >= until:
        return False
    return True


def _lines(path: Path):
    with path.open(encoding='utf-8', errors='replace') as fh:
        yield from fh


def read_transcript(path: Path, since: str | None = None, until: str | None = None) -> dict:
    """Usage for one transcript file. Never raises on a bad line; counts it."""
    since, until = parse_ts(since) if since else None, parse_ts(until) if until else None
    seen: dict[str, dict] = {}
    order: list[str] = []
    bad_lines = 0
    conflicting = 0
    no_id = 0
    tool_result_bytes = 0
    for raw in _lines(path):
        raw = raw.strip()
        if not raw:
            continue
        try:
            rec = json.loads(raw)
        except json.JSONDecodeError:
            bad_lines += 1
            continue
        if not isinstance(rec, dict):
            bad_lines += 1
            continue
        msg = rec.get('message') if isinstance(rec.get('message'), dict) else {}
        ts = rec.get('timestamp') if isinstance(rec.get('timestamp'), str) else None
        if rec.get('type') == 'user' and _in_window(ts, since, until):
            content = msg.get('content')
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get('type') == 'tool_result':
                        tool_result_bytes += len(json.dumps(block.get('content'), ensure_ascii=False).encode('utf-8'))
            continue
        if rec.get('type') != 'assistant':
            continue
        usage = msg.get('usage')
        if not isinstance(usage, dict) or not _in_window(ts, since, until):
            continue
        mid = msg.get('id')
        if not isinstance(mid, str) or not mid:
            no_id += 1
            continue
        row = {LABELS[k]: _int(usage.get(k)) for k in KEYS}
        iterations = usage.get('iterations')
        row['iterations'] = len(iterations) if isinstance(iterations, list) else 0
        row['model'] = msg.get('model') if isinstance(msg.get('model'), str) else 'unknown'
        if mid in seen:
            if any(seen[mid][label] != row[label] for label in LABELS.values()):
                conflicting += 1
            continue
        seen[mid] = row
        order.append(mid)
    rows = [seen[m] for m in order]
    by_model: dict[str, list[dict]] = {}
    for r in rows:
        by_model.setdefault(r['model'], []).append(r)
    return {
        'file': path.name,
        'totals': _totals(rows),
        'by_model': {m: _totals(rs) for m, rs in sorted(by_model.items())},
        'multi_iteration_requests': [m for m in order if seen[m]['iterations'] > 1],
        'duplicate_ids_with_different_usage': conflicting,
        'assistant_lines_without_id': no_id,
        'unreadable_lines': bad_lines,
        'output_size_proxy': {
            'label': 'output-size proxy (bytes, not tokens)',
            'transcript_bytes': path.stat().st_size,
            'tool_result_bytes': tool_result_bytes,
        },
    }


def build(main: Path, sub_files: list[Path], since=None, until=None) -> dict:
    main_r = read_transcript(main, since, until)
    subs = [read_transcript(p, since, until) for p in sub_files]
    return {
        'kind': 'transcript-visible usage',
        'window': {'since': since, 'until': until},
        'main_session': main_r,
        'subagents': subs,
        'subagents_totals': _totals_from([s['totals'] for s in subs]),
        'notes': [
            'Tokens are not cost. Compare only the same task on the same model.',
            'Input is cumulative per request; never attribute it to a single tool.',
            'Main session and subagents are reported separately; no grand total is computed.',
        ],
    }


def _totals_from(parts: list[dict]) -> dict:
    keys = list(LABELS.values()) + ['total_processed_input', 'total', 'requests']
    return {k: sum(p[k] for p in parts) for k in keys}


def _line(name: str, t: dict) -> str:
    return (f'{name}: requests={t["requests"]} uncached={t["uncached_input"]} '
            f'cache_read={t["cache_read_input"]} cache_creation={t["cache_creation_input"]} '
            f'processed_input={t["total_processed_input"]} output={t["output"]} total={t["total"]}')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('main')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--subagents-dir')
    g.add_argument('--no-subagents', action='store_true')
    ap.add_argument('--since')
    ap.add_argument('--until')
    ap.add_argument('--out')
    a = ap.parse_args(argv)

    main_path = Path(a.main)
    if not main_path.is_file():
        print(f'INPUT PROBLEM: transcript not found: {main_path}')
        return 2
    sub_files: list[Path] = []
    if not a.no_subagents:
        sub_dir = Path(a.subagents_dir) if a.subagents_dir else main_path.with_suffix('') / 'subagents'
        if a.subagents_dir and not sub_dir.is_dir():
            print(f'INPUT PROBLEM: subagents folder not found: {sub_dir}')
            return 2
        if sub_dir.is_dir():
            sub_files = sorted(sub_dir.glob('*.jsonl'))

    for flag, value in (('--since', a.since), ('--until', a.until)):
        if value is not None and parse_ts(value) is None:
            print(f'INPUT PROBLEM: {flag} is not an ISO-8601 time: {value!r}')
            return 2
    report = build(main_path, sub_files, a.since, a.until)
    m = report['main_session']
    if m['totals']['requests'] == 0 and report['subagents_totals']['requests'] == 0:
        print('INPUT PROBLEM: no assistant usage records found (wrong file or empty window)')
        return 2
    print(_line('main session', m['totals']))
    print(_line(f'subagents ({len(report["subagents"])} files)', report['subagents_totals']))
    flags = len(m['multi_iteration_requests']) + sum(len(s['multi_iteration_requests']) for s in report['subagents'])
    print(f'multi-iteration requests (flagged, not summed): {flags}')
    p = m['output_size_proxy']
    print(f'output-size proxy (bytes, not tokens), main: transcript={p["transcript_bytes"]} tool_results={p["tool_result_bytes"]}')
    if a.out:
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print(f'written: {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
