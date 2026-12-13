#!/usr/bin/env python3
"""Section and ID index of the requirement sources and catalogs listed in the project profile (stage 5).

Usage (from the project root; add --app <app> in a monorepo, or --profile PATH):
  build:  python -I -B -X utf8 <skill>/scripts/index_sources.py [--out <package>/index/sources.json]
  lookup: python -I -B -X utf8 <skill>/scripts/index_sources.py --index <package>/index/sources.json --lookup ID [ID ...]

build - for every file of every source (paths may be globs):
  sha256 and line count; Markdown sections (heading, level, line range, sha256 of the section text, and
  `refs`: every ID of ANY source pattern cited inside the section, i.e. the cross-references);
  every ID found with that source's id_patterns (docs) or tc_id_pattern (catalogs): its lines;
  `defined_at`, the first line where only Markdown markup precedes the ID (a list item, heading or table
  row; null when the ID is only cited); the section of that line (else of the first mention); the
  statement it starts (`statement` = [first, last] line: a heading's whole section, a table row, or a list
  item / paragraph with its continuation lines), its sha256 (`statement_sha256`, so a changed statement is
  detected and an approval of the old text becomes OUTDATED) and the IDs it cites (`refs`).
  Missing files are reported, never guessed. The output is deterministic (no timestamps), so two indexes
  can be compared (changes.py). Read-only on the sources; writes only --out.
lookup - prints, for each ID, every file and deepest section where it appears with the section's line
  range and the IDs that section cites (--defined-only: only where the source's own pattern finds it). Then Read only that range (offset/limit), never the whole
  document (T19, N2).
Exit codes: 0 ok | 1 a listed source is missing, or a looked-up ID is not in the index | 2 profile or index problem.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_profile  # noqa: E402

INDEX_VERSION = '1'
HEADING = re.compile(r'^(#{1,6})\s+(.+?)\s*#*\s*$')
# Only Markdown markup before the ID on its line = the line defines it (list item, heading, table row, bold).
DEF_PREFIX = re.compile(r'^[\s>*_|#+`\[-]*(\d{1,3}[.)]\s+)?[\s>*_|#+`\[-]*$')
BLOCK_START = re.compile(r'^\s*([-*+]\s|\d{1,3}[.)]\s|\||>)')


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def norm_line(line):
    return ' '.join(line.split())


def sections(lines):
    """[(title, level, start, end)], 1-based inclusive; a section runs to the next heading of the same or a higher level.
    Text before the first heading is '(preamble)'. Headings inside fenced code blocks are ignored."""
    heads, fence = [], False
    for i, line in enumerate(lines):
        if line.lstrip().startswith(('```', '~~~')):
            fence = not fence
        elif not fence and (m := HEADING.match(line)):
            heads.append((i + 1, len(m.group(1)), m.group(2)))
    out = []
    if not heads or heads[0][0] > 1:
        out.append(('(preamble)', 0, 1, (heads[0][0] - 1) if heads else len(lines)))
    for k, (start, level, title) in enumerate(heads):
        end = len(lines)
        for nstart, nlevel, _ in heads[k + 1:]:
            if nlevel <= level:
                end = nstart - 1
                break
        out.append((title, level, start, end))
    return out


def section_of(secs, line):
    """The deepest section containing the line."""
    best = None
    for title, level, start, end in secs:
        if start <= line <= end and (best is None or level >= best[1]):
            best = (title, level)
    return best[0] if best else None


def _indent(line):
    return len(line) - len(line.lstrip())


def statement_range(lines, secs, home):
    """The statement an ID line starts: a heading -> its whole section; a table row -> the row; a list item or
    paragraph -> the line plus its continuation (until a blank line, a heading, or a list item / table row /
    quote that is not indented deeper than the first line)."""
    first = lines[home - 1]
    if HEADING.match(first):
        for _t, _lv, s, e in secs:
            if s == home:
                return s, e
    end = home
    if not first.lstrip().startswith('|'):
        base = _indent(first)
        for n in range(home + 1, len(lines) + 1):
            line = lines[n - 1]
            if not line.strip() or HEADING.match(line) or (BLOCK_START.match(line) and _indent(line) <= base):
                break
            end = n
    return home, end


def spans(rxs, text):
    """[(start, end, ID)] of every match, without a match that lies inside a longer one
    (so `UF-03` inside `SL-UF-03` is not an ID of its own). Linear sweep over the sorted matches."""
    found = sorted({(m.start(), m.end(), m.group(0)) for rx in rxs for m in rx.finditer(text)}, key=lambda s: (s[0], -s[1]))
    out, max_end = [], -1
    for s in found:
        if s[1] <= max_end:          # an earlier (or same-start, longer) match covers it
            continue
        out.append(s)
        max_end = s[1]
    return out


def find_ids(rxs, text):
    return {s[2] for s in spans(rxs, text)}


def index_file(root, path, patterns, ref_patterns):
    with open(os.path.join(root, path), encoding='utf-8-sig', errors='replace') as f:
        text = f.read()
    lines = text.splitlines()
    norm = [norm_line(x) for x in lines]
    secs = sections(lines)
    own = [re.compile(p) for p in patterns]
    every = own + [re.compile(p) for p in ref_patterns if p not in patterns]
    line_spans = [spans(every, line) for line in lines]          # IDs never span lines: scan each line once

    def refs(s, e):
        return {i for sp in line_spans[s - 1:e] for _a, _b, i in sp}

    ids = {}
    for n, (line, found) in enumerate(zip(lines, line_spans), 1):
        for start, _end, ident in found:
            if not any(rx.fullmatch(ident) for rx in own):
                continue
            e = ids.setdefault(ident, {'lines': [], 'defined_at': None})
            if n not in e['lines']:
                e['lines'].append(n)
            if e['defined_at'] is None and DEF_PREFIX.match(line[:start]):
                e['defined_at'] = n
    for ident, e in ids.items():
        home = e['defined_at'] or e['lines'][0]
        s, end = statement_range(lines, secs, home)
        e['section'] = section_of(secs, home)
        e['statement'] = [s, end]
        e['statement_sha256'] = sha('\n'.join(norm[s - 1:end]))
        e['refs'] = sorted(refs(s, end) - {ident})
    out_secs = [{'title': t, 'level': lv, 'start': s, 'end': e, 'sha256': sha('\n'.join(norm[s - 1:e])), 'refs': sorted(refs(s, e))}
                for t, lv, s, e in secs]
    return {'path': path.replace('\\', '/'), 'sha256': sha(text), 'lines': len(lines), 'sections': out_secs,
            'ids': dict(sorted(ids.items()))}


def expand(root, pattern):
    return sorted(os.path.relpath(p, root).replace('\\', '/') for p in glob.glob(os.path.join(root, pattern), recursive=True)
                  if os.path.isfile(p))


def _patterns(item, key):
    pats = item.get(key) or []
    return [pats] if isinstance(pats, str) else list(pats)


def build_index(profile, root='.'):
    src = profile.get('sources', {})
    kinds = (('docs', 'id_patterns'), ('catalogs', 'tc_id_pattern'))
    all_pats = sorted({p for kind, key in kinds for item in src.get(kind, []) for p in _patterns(item, key)})
    out = {'index_version': INDEX_VERSION, 'analyzer_version': qa_profile.ANALYZER_VERSION,
           'ref_patterns': all_pats, 'docs': [], 'catalogs': [], 'missing': []}
    for kind, key in kinds:
        for item in src.get(kind, []):
            files = expand(root, item['path'])
            if not files:
                out['missing'].append({'kind': kind, 'id': item['id'], 'path': item['path']})
            entry = {'id': item['id'], 'path': item['path'], 'patterns': _patterns(item, key)}
            for k in ('kind', 'status_hint', 'feature', 'read_only'):
                if k in item:
                    entry[k] = item[k]
            entry['files'] = [index_file(root, f, entry['patterns'], all_pats) for f in files]
            entry['id_count'] = len({i for f in entry['files'] for i in f['ids']})
            out[kind].append(entry)
    return out


def summary(idx):
    rows = [f'{"doc" if k == "docs" else "catalog"} {e["id"]}: {len(e["files"])} file(s), {sum(len(f["sections"]) for f in e["files"])} sections, '
            f'{e["id_count"]} IDs' for k in ('docs', 'catalogs') for e in idx[k]]
    rows += [f'MISSING {m["kind"]} {m["id"]}: {m["path"]}' for m in idx['missing']]
    return rows


def lookup(idx, ident):
    """[(source id, path, title, start, end, other refs, own lines)]: the deepest sections that mention the ID."""
    hits = []
    for kind in ('docs', 'catalogs'):
        for e in idx[kind]:
            for f in e['files']:
                for s in f['sections']:
                    if ident not in s['refs']:
                        continue
                    if any(ident in c['refs'] and c['level'] > s['level'] and s['start'] <= c['start'] <= s['end'] for c in f['sections']):
                        continue      # a deeper section holds it
                    own = f['ids'].get(ident, {}).get('lines', [])
                    hits.append((e['id'], f['path'], s['title'], s['start'], s['end'],
                                 [r for r in s['refs'] if r != ident], [n for n in own if s['start'] <= n <= s['end']]))
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser(description='Index the requirement sources and catalogs of the profile, or look IDs up')
    ap.add_argument('--out')
    ap.add_argument('--index', help='an existing index (for --lookup)')
    ap.add_argument('--lookup', nargs='+', metavar='ID')
    ap.add_argument('--defined-only', action='store_true', help='with --lookup: only the sections that define the ID')
    qa_profile.add_profile_args(ap)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if a.lookup:
        if not a.index or not os.path.isfile(a.index):
            print('ERROR: --lookup needs --index <existing sources.json>', file=sys.stderr)
            return 2
        with open(a.index, encoding='utf-8') as f:
            idx = json.load(f)
        if idx.get('index_version') != INDEX_VERSION:
            print(f'ERROR: index version {idx.get("index_version")} != {INDEX_VERSION}; rebuild the index', file=sys.stderr)
            return 2
        missing = 0
        for ident in a.lookup:
            hits = [h for h in lookup(idx, ident) if h[6] or not a.defined_only]
            if not hits:
                print(f'{ident}: NOT IN INDEX')
                missing += 1
            for sid, path, title, s, e, refs, own in hits:
                print(f'{ident}: {sid} {path}:{s}-{e} "{title}"' + (f' lines {own}' if own else ' (cited)')
                      + (f' cites {", ".join(refs[:12])}' + (' ...' if len(refs) > 12 else '') if refs else ''))
        return 1 if missing else 0
    try:
        profile = qa_profile.profile_from_args(a)
    except qa_profile.ProfileError as e:
        print('ERROR: project profile problem:\n' + '\n'.join(f'  - {p}' for p in e.problems), file=sys.stderr)
        return 2
    idx = build_index(profile, a.root)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(idx, f, indent=1, ensure_ascii=False)
            f.write('\n')
    print('\n'.join(summary(idx)))
    return 1 if idx['missing'] else 0


if __name__ == '__main__':
    sys.exit(main())
