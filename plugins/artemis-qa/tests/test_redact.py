"""Secret redaction (scripts/redact.py) on captures printed the way pretty_dio_logger prints them.

Synthetic values only. The helpers below follow the logger's layout (maxWidth 90, 4 spaces per level): a long
value is cut over several lines, which is how the rest of a token used to survive redaction.
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'scripts'))
import api_query  # noqa: E402
import redact  # noqa: E402
from capture import pretty_dio  # noqa: E402

WIDTH, TAB = 90, '    '
BAR = '═' * WIDTH


def cut(text, n):
    return [text[i:i + n] for i in range(0, len(text), n)]


def dart(v):
    if isinstance(v, dict):
        return '{' + ', '.join(f'{k}: {dart(x)}' for k, x in v.items()) + '}'
    if isinstance(v, list):
        return '[' + ', '.join(map(dart, v)) + ']'
    return {None: 'null', True: 'true', False: 'false'}[v] if v is None or isinstance(v, bool) else str(v)


def block(text):
    return [f'║ {c}' for c in cut(text, WIDTH)]


def table(data):
    out = []
    for k, v in data.items():
        pre = f'╟ {k}: '
        out += [pre] + block(dart(v)) if len(pre) + len(dart(v)) > WIDTH else [pre + dart(v)]
    return out


def pretty(data, tab=1, item=False):
    out = [f'║{TAB * tab}{{'] if tab == 1 or item else []
    ind = TAB * (tab + 1)
    for n, (k, v) in enumerate(data.items()):
        comma = ',' if n < len(data) - 1 else ''
        if isinstance(v, dict):
            out += [f'║{ind} "{k}": {{'] + pretty(v, tab + 1)
        elif isinstance(v, list):
            out.append(f'║{ind} "{k}": [')
            for e in v:
                out += pretty(e, tab + 2, True) if isinstance(e, dict) else [f'║{TAB * (tab + 3)} {dart(e)},']
            out.append(f'║{ind} ]{comma}')
        else:
            text, width = f'"{v}"' if isinstance(v, str) else dart(v), WIDTH - len(ind)
            if len(text) + len(ind) > width:
                out += [f'║{ind} {json.dumps(k) + ":" if i == 0 else ""} {c}' for i, c in enumerate(cut(text, width))]
            else:
                out.append(f'║{ind} "{k}": {text}{comma}')
    return out + [f'║{TAB * tab}}}']


def call(url, request, response):
    """One logged call. request / response: a dict (table / pretty map) or a string (cut every 90 characters)."""
    rows = [f'╔╣ Request ║ POST ', f'║  {url}', f'╚{BAR}╝', '╔ Headers ', '╟ content-type: application/json', f'╚{BAR}╝',
            '╔ Body ', *(table(request) if isinstance(request, dict) else block(request)), f'╚{BAR}╝',
            '╔╣ Response ║ POST ║ Status: 200 OK  ║ Time: 120 ms', f'║  {url}', f'╚{BAR}╝', '╔ Body', '║',
            *(pretty(response) if isinstance(response, dict) else block(response)), '║', f'╚{BAR}╝']
    return [f'I/flutter ( 4242): {r}\n' for r in rows]


def parse(url='https://uat-api.example.net/api/login', request=None, response=None):
    calls, _ = pretty_dio.parse(call(url, request or {'a': 1}, response or {'ok': True}), ['content-type'])
    return calls[0]


def opaque(tag, n=260):
    return (tag + 'Zq7') * (n // (len(tag) + 3) + 1)


FAKE_JWT = 'eyJhbGciOiJIUzI1NiJ9.' + opaque('PAYLOAD') + '.' + opaque('SIGN', 60)


class Wrapped(unittest.TestCase):
    def assertClean(self, call_, *secrets):
        text = json.dumps(call_, ensure_ascii=False)
        for s in secrets:
            self.assertNotIn(s, text)

    def test_long_values_in_a_response(self):
        c = parse(response={'accessToken': opaque('OPAQUE'), 'jwt': FAKE_JWT, 'data': FAKE_JWT, 'name': 'Mona'})
        self.assertClean(c, 'OPAQUEZq7', 'PAYLOADZq7', 'SIGNZq7')
        self.assertIn('"name": "Mona"', c['response_body'])

    def test_long_values_in_a_request(self):
        c = parse(request={'user': 'qa', 'refreshToken': opaque('REFRESH'), 'idJwt': FAKE_JWT, 'city': 'Cairo',
                           'device': {'os': 'android', 'note': 'x' * 60, 'password': 'two words', 'lang': 'ar'}})
        self.assertClean(c, 'REFRESHZq7', 'PAYLOADZq7', 'SIGNZq7', 'two words', 'words')
        for kept in ('user: qa', 'city: Cairo', 'os: android', 'lang: ar'):
            self.assertIn(kept, c['request_body'])

    def test_nested_maps_in_a_request(self):
        c = parse(request={'outer': {'inner': {'deviceToken': opaque('DEEP')}, 'title': 'ready', 'tokens': ['INLINE1', 'INLINE2'],
                                     'last': 'kept'}})
        self.assertClean(c, 'DEEPZq7', 'INLINE1', 'INLINE2')
        self.assertIn('title: ready', c['request_body'])
        self.assertIn('last: kept', c['request_body'])

    def test_text_bodies(self):
        body = json.dumps({'note': 'y' * 80, 'refreshToken': opaque('RAW'), 'password': 'a b', 'page': 3})
        c = parse(request=body, response=body)
        self.assertClean(c, 'RAWZq7', 'a b')
        self.assertIn('"page": 3', c['response_body'])

    def test_long_plain_text_is_kept_as_printed(self):
        c = parse(response={'message': 'Order 1042 was created. ' * 10, 'id': 5})
        self.assertGreater(c['response_body'].count('\n'), 4)
        self.assertNotIn(redact.MARK, c['response_body'])

    def test_lists_and_maps_under_a_secret_key(self):
        c = parse(response={'tokens': ['LISTED1', 'LISTED2'], 'credentials': {'login': 'NESTED1', 'n': None}, 'id': 5})
        self.assertClean(c, 'LISTED1', 'LISTED2', 'NESTED1')
        self.assertIn('"n": null', c['response_body'])
        self.assertIn('"id": 5', c['response_body'])


class Values(unittest.TestCase):
    def test_keys(self):
        for k in ('password', 'confirmPassword', 'client_secret', 'apiKey', 'x-api-key', 'fcmToken', 'otp', 'loginOtp', 'PIN',
                  'cardPin', 'cvv', 'firebaseDeviceId', 'Set-Cookie', 'sessionId', 'Authorization'):
            self.assertTrue(redact.is_secret_key(k), k)
        for k in ('shipping', 'option', 'pinned', 'tokenExpiresIn', 'token_type', 'name', 'id', 'total', 'key', ''):
            self.assertFalse(redact.is_secret_key(k), k)

    def test_evidence_values_are_kept(self):
        c = parse(request={'otp': None}, response={'accessToken': None, 'password': '', 'hasToken': True, 'otp': 1234})
        self.assertIn('otp: null', c['request_body'])
        for kept in ('"accessToken": null', '"password": ""', '"hasToken": true'):
            self.assertIn(kept, c['response_body'])
        self.assertNotIn('1234', c['response_body'])

    def test_urls(self):
        url = 'https://qa:pw123@uat-api.example.net/api/x?access_token=URLSECRET&page=2&sig=SIGNED9'
        c = parse(url=url, response={'resetLink': 'https://app.example.net/reset?token=MAILED77&lang=ar'})
        self.assertEqual((c['host'], c['path']), ('uat-api.example.net', '/api/x'))
        text = json.dumps(c)
        for s in ('pw123', 'URLSECRET', 'SIGNED9', 'MAILED77'):
            self.assertNotIn(s, text)
        self.assertIn('page=2', c['url'])
        self.assertIn('lang=ar', c['response_body'])

    def test_plain_text(self):
        for text in ('Order total: 840, status: New', 'GET /api/orders/1042 -> 200', '{id: 5, at: 12:30:10, url: https://a.example/b}'):
            self.assertEqual(redact.redact_text(text), text)

    def test_a_secret_after_other_text(self):
        for text, kept in (('message: login failed password: ab cd', 'login failed'), ('{a: https://x.example/y, pin: 99, b: 1}', 'b: 1'),
                           ('{accessToken: //b64+/tail==, n: 2}', 'n: 2')):
            out = redact.redact_text(text)
            self.assertIn(kept, out)
            for secret in ('ab cd', '99', 'tail'):
                self.assertNotIn(secret, out)

    def test_kept_headers(self):
        self.assertEqual(redact.redact_headers({'X-Api-Key': 'abc', 'Accept-Language': 'ar'}),
                         {'X-Api-Key': redact.MARK, 'Accept-Language': 'ar'})

    def test_twice_is_the_same(self):
        c = parse(url='https://h.example/a?token=T1', request={'refreshToken': opaque('R'), 'password': 'a b'},
                  response={'accessToken': opaque('A'), 'tokens': ['L1'], 'otp': 12, 'message': 'long text ' * 20, 'n': None})
        self.assertEqual(redact.redact_call(c), c)

    def test_large_body_is_fast(self):
        body = json.dumps([{'id': i, 'name': 'n' * 20, 'at': '12:30', 'url': 'https://a.example/i?x=1'} for i in range(4000)])
        start = time.time()
        redact.redact_text(body)
        redact.redact_text(body.replace('"', ''))
        self.assertLess(time.time() - start, 5)


class OldCaptures(unittest.TestCase):
    """api.json files written before 1.0.3 can still hold the wrapped part of a secret."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.ev = os.path.join(self.dir, 'run-2026-01-02-uat', 'evidence', 'TC-01')
        old = {'method': 'POST', 'url': 'https://h.example/a?token=OLDURL', 'path': '/a', 'status': 200, 'headers': {}, 'ms': 1,
               'accept_language': None,
               'request_body': 'user: qa\n refreshToken: \n ' + '\n '.join(cut(opaque('OLDREQ'), 90)) + '\n lang: ar',
               'response_body': '{\n         "accessToken": "<redacted>\n          ' + opaque('OLDRES', 70) + '"\n         "id": 5\n    }'}
        pretty_dio.write_evidence(self.ev, [old], [])

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = redact.main([self.dir, *args])
        return code, out.getvalue()

    def test_read_back_clean(self):
        text = json.dumps(api_query.load(self.ev))
        for s in ('OLDURL', 'OLDREQZq7', 'OLDRESZq7'):
            self.assertNotIn(s, text)
        self.assertIn('lang: ar', text)

    def test_scan_then_fix(self):
        code, out = self.run_cli()
        self.assertEqual(code, 1, out)
        self.assertNotIn('OLD', out)
        self.assertEqual(self.run_cli('--fix')[0], 0)
        self.assertEqual(self.run_cli()[0], 0)
        for name in ('api.json', 'api.log'):
            with open(os.path.join(self.ev, name), encoding='utf-8') as f:
                text = f.read()
            for s in ('OLDURL', 'OLDREQZq7', 'OLDRESZq7'):
                self.assertNotIn(s, text)

    def test_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(redact.main([]), 2)


if __name__ == '__main__':
    unittest.main()
