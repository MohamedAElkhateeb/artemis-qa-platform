#!/usr/bin/env python3
"""Re-record logcat.txt: run react-native/artemisHttpLogger.js against a real XMLHttpRequest. Dev tool, not a test.

Needs Python Playwright, Google Chrome and axios's browser bundle (dist/axios.min.js, passed as AXIOS_JS).
A local server answers synthetic API calls; the page makes them with axios, with XMLHttpRequest using the
blob and json response types (what fetch() does in React Native), with FormData, and with calls that fail.
Each console.log line is written the way `adb logcat -v time` prints the ReactNativeJS tag.
All values are synthetic.
  AXIOS_JS=/path/to/axios.min.js python3 record_logcat.py
"""
import http.server
import json
import os
import socket
import threading
import time
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
LOGGER = os.path.join(HERE, '..', '..', '..', 'react-native', 'artemisHttpLogger.js')
TOKEN = 'eyJhbGciOiJIUzI1NiJ9.' + 'PAYLOADzz' * 40 + '.SIGNzz'
ORDERS = [{'id': 1042 - i, 'status': 'New' if i == 0 else 'Delivered', 'note': 'Caf\u00e9 order %d \U0001F4E6\U0001F4E6\U0001F4E6 livr\u00e9e' % (1042 - i)}
          for i in range(60)]


class Api(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype='application/json'):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', '*')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except BrokenPipeError:   # the page gave up on purpose (timeout test)
            pass

    def do_OPTIONS(self):
        self.send(204, b'')

    def do_GET(self):
        p = self.path
        if p.startswith('/page'):
            return self.send(200, PAGE, 'text/html')
        if p.startswith('/api/orders/1042'):
            return self.send(200, json.dumps({'success': True, 'result': {'id': 1042, 'totalWithVat': None, 'status': 'New'}}))
        if p.startswith('/api/orders'):
            return self.send(200, json.dumps({'success': True, 'result': ORDERS}, ensure_ascii=False))
        if p.startswith('/api/fail'):
            return self.send(500, 'Internal error at /api/fail', 'text/plain')
        if p.startswith('/api/huge'):
            return self.send(200, json.dumps({'blob': 'x' * 100000}))
        if p.startswith('/api/slow'):
            time.sleep(2)
            return self.send(200, '{}')
        self.send(404, '{"message":"not found"}')

    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length') or 0))
        if self.path.startswith('/api/login'):
            return self.send(200, json.dumps({'success': True, 'accessToken': TOKEN, 'refreshToken': 'REFRESHzz' * 30,
                                              'user': {'name': 'Mona', 'sessionId': 'SESSIONzz9'}, 'tokens': ['LISTzz1', 'LISTzz2']},
                                             ensure_ascii=False))
        self.send(200, '{"uploaded": true}')


SCRIPT = r'''
const api = axios.create({ baseURL: BASE, headers: { 'Accept-Language': 'ar', 'X-Api-Key': 'HEADERKEYzz' } });
const xhr = (method, path, type) => new Promise(done => {
  const r = new XMLHttpRequest(); r.open(method, BASE + path); r.responseType = type;
  r.addEventListener('loadend', () => done()); r.send();
});
(async () => {
  await api.post('/api/login', { userName: 'qa', password: 'two words', otp: 4821 },
                 { headers: { Authorization: 'Bearer BEARERzz77' } });
  await api.get('/api/orders', { params: { page: 2, access_token: 'URLTOKzz' } });
  await api.get('/api/orders/1042');
  await api.get('/api/fail').catch(() => {});
  await api.get('/api/huge');
  await api.get('/api/slow', { timeout: 300 }).catch(() => {});
  await axios.get('http://127.0.0.1:' + CLOSED + '/api/down').catch(() => {});
  const form = new FormData(); form.append('photo', new Blob(['abc']), 'a.png'); form.append('caption', 'hi');
  await api.post('/api/upload', form);
  await xhr('GET', '/api/orders/1042', 'blob');
  await xhr('GET', '/api/orders/1042', 'json');
  global.ErrorUtils.getGlobalHandler()(new TypeError("undefined is not an object (evaluating 'order.total.toFixed')"), false);
  await new Promise(r => setTimeout(r, 300));
  console.log('DONE');
})();
'''


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def main():
    global PAGE
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Api)
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    with open(os.environ['AXIOS_JS'], encoding='utf-8') as f:
        axios_js = f.read()
    with open(LOGGER, encoding='utf-8') as f:
        logger = f.read()
    PAGE = ('<!doctype html><meta charset="utf-8"><script>' + axios_js + '</script><script>'
            'var global = window; var __handled = [];'
            'global.ErrorUtils = { h: function (e) { __handled.push(String(e)); },'
            ' getGlobalHandler: function () { return this.h; }, setGlobalHandler: function (f) { this.h = f; } };'
            'var module = { exports: {} };' + logger + 'module.exports.installArtemisHttpLogger({ enabled: true });'
            'module.exports.installArtemisHttpLogger({ enabled: true });'
            f'var BASE = "{base}", CLOSED = {free_port()};' + SCRIPT + '</script>')
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    out, done = [], threading.Event()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'), args=['--no-sandbox'])
        page = b.new_page()

        def on_console(msg):
            if msg.text == 'DONE':
                done.set()
            elif msg.type == 'log':
                out.append(msg.text)
        page.on('console', on_console)
        page.goto(base + '/page')
        done.wait(30)
        b.close()
    srv.shutdown()
    lines = ['--------- beginning of main', '12-18 15:20:00.001 I/ActivityManager(  612): Start proc com.example.shop']
    for i, t in enumerate(out):
        lines.append(f'12-18 15:20:{1 + i // 10:02d}.{(i * 37) % 1000:03d} I/ReactNativeJS( 4242): {t}')
    lines.append("12-18 15:20:59.500 E/ReactNativeJS( 4242): TypeError: Cannot read property 'map' of undefined")
    lines.append('12-18 15:20:59.600 W/ReactNativeJS( 4242): Possible unhandled promise rejection')
    with open(os.path.join(HERE, 'logcat.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'{len(out)} lines recorded')


if __name__ == '__main__':
    main()
