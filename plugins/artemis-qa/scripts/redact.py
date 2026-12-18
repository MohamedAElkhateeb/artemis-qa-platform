#!/usr/bin/env python3
"""Secret redaction shared by the capture adapter and the report scripts.

A secret is recognised by its key name (whole value removed, whatever it contains) or by its shape (JWT,
bearer / basic credentials). Covered places: request and response bodies as PrettyDioLogger prints them,
kept headers, URL query parameters and URL user info, and log lines.

PrettyDioLogger wraps a long value over several lines. Bodies are therefore split into entries (a key line and
its continuation lines) and each entry is judged as a whole, so the wrapped part of a token never survives.
`null`, `true`, `false` and empty values are kept: they are evidence, not secrets.

Limits: key names decide, so a secret under a neutral name (for example `"data": "<opaque string>"`) is not
recognised; and inside a one-line Dart map a password that itself contains `, word: ` is cut there.

Usage (from the project root), for runs captured by a plugin version before 1.0.3:
  python -I -B -X utf8 <skill>/scripts/redact.py <runs.dir>         list captures that still hold a secret
  python -I -B -X utf8 <skill>/scripts/redact.py <runs.dir> --fix   rewrite their api.json and api.log redacted
Values are never printed. Reports already built from such a run must be built again.
Exit codes: 0 clean or fixed | 1 captures with secrets found | 2 usage problem.
"""
import glob
import json
import os
import re
import sys

MARK = '<redacted>'
# matched inside the key name, lower-cased, without separators
PARTS = ('password', 'passwd', 'passcode', 'secret', 'token', 'apikey', 'accesskey', 'privatekey', 'credential',
         'authorization', 'cookie', 'sessionid', 'deviceid')
WORDS = {'pwd', 'otp', 'pin', 'cvv', 'cvc', 'jwt'}                       # matched as whole words of the key name
NOT_SECRET = {'expires', 'expiry', 'expiration', 'expired', 'type', 'count', 'length', 'policy', 'required'}
QUERY_EXTRA = {'sig', 'signature', 'key', 'xamzsignature', 'xamzcredential', 'xgoogsignature', 'xgoogcredential'}
PLAIN = {'', '""', 'null', 'true', 'false', '{}', '[]', MARK, f'"{MARK}"'}

JWT = re.compile(r'eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+(?:\.[A-Za-z0-9_\-]*)*')
AUTH = re.compile(r'(?i)\b(bearer|basic)\s+(?!<redacted>)[A-Za-z0-9._~+/=\-]{6,}')
USERINFO = re.compile(r'(?i)(\bhttps?://)[^/\s@"\'<>]+@')
QUERY = re.compile(r'(?m)(^|[?&;\s])([\w.\-\[\]%]+)=([^&\s"\'#<>]+)')
JSON_STR = re.compile(r'(\\*"([\w.\- ]+)\\*"\s*:\s*)(\\*")((?:(?!\3).)*)(\3|$)', re.S)
JSON_NUM = re.compile(r'("([\w.\- ]+)"\s*:\s*)(-?\d[\d.]*)')
MAP_KEY = re.compile(r'(?<![\w"\\.\-/])([A-Za-z_][\w.\-]*):[ \t]*')                # `key: value`, as Dart prints a map
MAP_END = re.compile(r'(?m),\s*[A-Za-z_][\w.\-]*:\s|\}\s*(?:[,}\]]|$)|$')
GROUP = re.compile(r'(?<![\w.\-])(\\*"?)([A-Za-z_][\w.\- ]*)\1\s*:\s*(?=[{\[])')  # a key whose value is a one-line map or list
KEY_LINE = re.compile(r'^(\s*)"((?:[^"\\]|\\.)*)"(\s*:\s?)(.*)$', re.S)  # a key line of a pretty-printed response
TABLE_KEY = re.compile(r'^(\s?)([^\s:{}\[\]"][^:{}\[\]"]*)(:)\s?(.*)$', re.S)  # `key: value`, a request body row


def is_secret_key(key):
    words = re.findall(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+', key or '')
    words = {w.lower() for w in words}
    if words & NOT_SECRET:
        return False
    flat = re.sub(r'[^a-z0-9]', '', (key or '').lower())
    return bool(words & WORDS) or flat in WORDS or any(p in flat for p in PARTS)


def _query(m):
    flat = re.sub(r'[^a-z0-9]', '', m.group(2).lower())
    if m.group(3) in PLAIN or not (is_secret_key(m.group(2)) or (m.group(1) in '?&;' and m.group(1) and flat in QUERY_EXTRA)):
        return m.group(0)
    return f'{m.group(1)}{m.group(2)}={MARK}'


def _groups(text):
    """Replace the whole map or list that follows a secret key on the same line: `tokens: [a, b]`."""
    out, pos = [], 0
    for m in GROUP.finditer(text):
        if m.start() < pos or not is_secret_key(m.group(2)):
            continue
        depth, end = 0, m.end()
        while end < len(text):
            depth += {'{': 1, '[': 1, '}': -1, ']': -1}.get(text[end], 0)
            end += 1
            if depth == 0:
                break
        value = text[m.end():end]
        if value not in PLAIN and value != f'["{MARK}"]':
            quote = m.group(1)
            out += [text[pos:m.end()], f'{quote}{MARK}{quote}']
            pos = end
    return ''.join(out) + text[pos:]


def _map_values(text):
    """`password: a b, name: x` -> `password: <redacted>, name: x`. The value ends at the next `, key: `."""
    out, pos = [], 0
    for m in MAP_KEY.finditer(text):
        if m.start() < pos or not is_secret_key(m.group(1)):
            continue
        end = MAP_END.search(text, m.end()).start()
        if text[m.end():end].strip() not in PLAIN:
            out += [text[pos:m.end()], MARK]
            pos = end
    return ''.join(out) + text[pos:]


def redact_text(text):
    """Redact secrets inside one piece of text (a log line, a URL, a one-line body)."""
    if not text:
        return text
    text = USERINFO.sub(r'\1', text)
    text = JWT.sub('<JWT>', text)
    text = AUTH.sub(rf'\1 {MARK}', text)
    text = _groups(QUERY.sub(_query, text))
    text = JSON_STR.sub(lambda m: m.group(0) if not is_secret_key(m.group(2)) or not m.group(4)
                        else f'{m.group(1)}{m.group(3)}{MARK}{m.group(3)}', text)
    text = JSON_NUM.sub(lambda m: f'{m.group(1)}"{MARK}"' if is_secret_key(m.group(2)) else m.group(0), text)
    return _map_values(text)


def _indent(line):
    return len(line) - len(line.lstrip(' '))


def _pretty(lines):
    """A response printed by _printPrettyMap: `"key": value` lines; a wrapped value continues one space deeper."""
    out, i, forced = [], 0, None                                        # forced: indent of an open secret list / map
    while i < len(lines):
        line = lines[i]
        i += 1
        if forced is not None and line.strip() and _indent(line) <= forced:
            forced = None
            if re.fullmatch(r'\s*[}\]],?\s*', line):
                out.append(line)
                continue
        m = KEY_LINE.match(line)
        if not m:
            bare = line.strip().rstrip(',')
            if forced is not None and bare not in PLAIN and bare not in ('{', '}', '[', ']'):
                line = ' ' * _indent(line) + MARK + (',' if line.rstrip().endswith(',') else '')
            out.append(redact_text(line))
            continue
        lead, key, sep, value = m.groups()
        block = [line]
        if value.startswith('"'):
            while i < len(lines) and lines[i].strip() and _indent(lines[i]) > len(lead):
                block.append(lines[i])
                value += lines[i][len(lead) + 1:]
                i += 1
        comma = ',' if value.rstrip().endswith(',') else ''
        bare = value.strip().removesuffix(',').strip()
        secret = is_secret_key(key)
        if bare in ('{', '['):
            if secret and forced is None:
                forced = len(lead)
            out.append(line)
        elif (secret or forced is not None) and bare not in PLAIN:
            out.append(f'{lead}"{key}"{sep}"{MARK}"{comma}')
        else:
            clean = redact_text(value)
            out += block if clean == value else [f'{lead}"{key}"{sep}{clean}']
    return out


def _table(rows):
    """A request body printed as a table: a `key: value` row, then the wrapped lines of its value."""
    out = []
    for block in rows:
        m = TABLE_KEY.match(block[0])
        if not m:
            joined = ''.join(block)
            clean = redact_text(joined)
            out += block if clean == joined else [clean]
            continue
        lead, key, sep, value = m.groups()
        value += ''.join(x[1:] if x.startswith(' ') else x for x in block[1:])
        if is_secret_key(key):
            clean = value if value.strip() in PLAIN else MARK
        else:
            clean = redact_text(value)
        out += block if clean == value else [f'{lead}{key}{sep} {clean}']
    return out


def redact_body(lines, frames=None):
    """Redact a body given as printed lines (frame character removed). Returns lines.

    frames: the frame character of each line when known; `╟` starts a table row and `║` continues it.
    Without it (a body read back from api.json) the rows are recognised by their shape.
    """
    if not lines:
        return []
    first = next((x.strip() for x in lines if x.strip()), '')
    if first in ('{', '[', '{}', '[]') or KEY_LINE.match(lines[0]):
        return _pretty(lines)
    if frames and '╟' in frames:
        rows = []
        for line, frame in zip(lines, frames):
            if frame == '╟' or not rows:
                rows.append([line])
            else:
                rows[-1].append(line)
        return _table(rows)
    if not frames and TABLE_KEY.match(lines[0]):
        rows = []
        for line in lines:
            if TABLE_KEY.match(line) or not rows:
                rows.append([line])
            else:
                rows[-1].append(line)
        return _table(rows)
    joined = ''.join(x[1:] if x.startswith(' ') else x for x in lines)  # plain text, cut every maxWidth characters
    clean = redact_text(joined)
    return lines if clean == joined else [clean]


def redact_json(value, secret=False):
    """Redact a parsed JSON value by key name: a secret key's value (string, number, list or map) becomes MARK.
    null, true, false and empty values are kept; other strings still go through redact_text (JWTs, URLs)."""
    if isinstance(value, dict):
        return {k: redact_json(v, secret or is_secret_key(k)) for k, v in value.items()}
    if secret:
        return value if value is None or isinstance(value, bool) or value in ('', [], {}) else MARK
    if isinstance(value, list):
        return [redact_json(v) for v in value]
    return redact_text(value) if isinstance(value, str) else value


def redact_headers(headers):
    return {k: MARK if is_secret_key(k) and str(v).strip() not in PLAIN else redact_text(str(v))
            for k, v in (headers or {}).items()}


def redact_call(call):
    """Redact one call read back from api.json (captures written by older plugin versions)."""
    c = dict(call)
    for k in ('url', 'path'):
        c[k] = redact_text(c.get(k))
    c['headers'] = redact_headers(c.get('headers'))
    for k in ('request_body', 'response_body'):
        if isinstance(c.get(k), str):
            c[k] = '\n'.join(redact_body(c[k].split('\n'))) or None
    return c


def redact_capture(data):
    if isinstance(data, dict):
        out = {**data, 'calls': [redact_call(c) for c in data.get('calls', [])]}
        for key in ('flutter_errors', 'app_errors'):
            if key in data:
                out[key] = [redact_text(e) for e in data[key]]
        return out
    return [redact_call(c) for c in data]


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    fix = '--fix' in args
    dirs = [a for a in args if not a.startswith('--')]
    if len(dirs) != 1 or not os.path.isdir(dirs[0]) or any(a.startswith('--') and a != '--fix' for a in args):
        print('usage: redact.py <runs.dir> [--fix]', file=sys.stderr)
        return 2
    found = 0
    files = sorted(glob.glob(os.path.join(dirs[0], '**', 'api.json'), recursive=True))
    for path in files:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        clean = redact_capture(data)
        if clean == data:
            continue
        found += 1
        print(f'{"FIXED" if fix else "SECRET FOUND"}: {path}')
        if fix:
            from capture import pretty_dio
            if not isinstance(clean, dict):
                clean = {'calls': clean, 'flutter_errors': []}
            key = 'app_errors' if 'app_errors' in clean else 'flutter_errors'
            pretty_dio.write_evidence(os.path.dirname(path), clean['calls'], clean.get(key, []), key)
    print(f'{found} of {len(files)} capture(s) ' + ('rewritten' if fix else 'hold a secret'))
    return 1 if found and not fix else 0


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main())
