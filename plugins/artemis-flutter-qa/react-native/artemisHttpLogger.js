/*
 * ARTEMIS HTTP logger for React Native (debug builds only).
 * Part of the artemis-flutter-qa plugin: https://github.com/MohamedAElkhateeb/artemis-qa-platform (MIT).
 *
 * Prints every HTTP call to the device log so the QA plugin can read it with `adb logcat`, the same way
 * PrettyDioLogger does for Flutter. It patches XMLHttpRequest, which React Native's fetch() and axios both
 * use, so one call at app start covers both.
 *
 *   import { installArtemisHttpLogger } from './artemisHttpLogger';
 *   if (__DEV__) installArtemisHttpLogger();      // first lines of index.js, before any request
 *
 * Output lines look like:  ARTEMIS_HTTP|v1|<call id>|<part>|<parts>|<part of a JSON record>
 * A record is cut into parts because Android cuts long log lines.
 * Authorization, cookie and API-key header values are masked here; the plugin also redacts bodies, URLs
 * and headers on the computer before anything is saved. Never ship this in a release build.
 */
'use strict';

var MARK = 'ARTEMIS_HTTP|v1|';
var ERR_MARK = 'ARTEMIS_ERR|v1|';
var PART = 1000;                 // characters per log line (non-Latin text is up to 3 bytes a character; logcat cuts ~4 KB)
var MASKED_HEADERS = /^(authorization|proxy-authorization|cookie|set-cookie|x-api-key|api-key|x-auth-token)$/i;
var installed = false;
var counter = 0;

function newId() {
  counter += 1;
  return Date.now().toString(36) + '-' + counter.toString(36);
}

function print(line) {
  // console.log reaches logcat as tag ReactNativeJS in debug builds.
  console.log(line);
}

function emit(record) {
  var text;
  try { text = JSON.stringify(record); } catch (e) { return; }
  // Cut every PART characters, never between the two halves of an emoji (a surrogate pair).
  var chunks = [], start = 0;
  while (start < text.length) {
    var end = Math.min(start + PART, text.length);
    var code = text.charCodeAt(end - 1);
    if (end < text.length && code >= 0xD800 && code <= 0xDBFF) end -= 1;
    chunks.push(text.slice(start, end));
    start = end;
  }
  if (!chunks.length) chunks.push('');
  for (var i = 0; i < chunks.length; i++) {
    print(MARK + record.id + '|' + (i + 1) + '|' + chunks.length + '|' + chunks[i]);
  }
}

function cut(text, max) {
  if (typeof text !== 'string') return { text: text, truncated: false };
  return text.length > max ? { text: text.slice(0, max), truncated: true } : { text: text, truncated: false };
}

function describeBody(body) {
  if (body === undefined || body === null) return null;
  if (typeof body === 'string') return body;
  if (typeof FormData !== 'undefined' && body instanceof FormData) {
    var names = [];
    try {
      var parts = typeof body.getParts === 'function' ? body.getParts() : [];
      for (var i = 0; i < parts.length; i++) {
        var cd = (parts[i].headers && (parts[i].headers['content-disposition'] || '')) || '';
        var m = /name="([^"]*)"/.exec(cd);
        names.push(m ? m[1] : '?');
      }
    } catch (e) { /* ignore */ }
    return '[FormData' + (names.length ? ': ' + names.join(', ') : '') + ']';
  }
  if (typeof Blob !== 'undefined' && body instanceof Blob) return '[Blob ' + (body.size || 0) + ' bytes]';
  if (typeof ArrayBuffer !== 'undefined' && body instanceof ArrayBuffer) return '[ArrayBuffer ' + body.byteLength + ' bytes]';
  try { return JSON.stringify(body); } catch (e) { return '[' + typeof body + ']'; }
}

function parseResponseHeaders(raw) {
  var out = {};
  String(raw || '').split(/\r?\n/).forEach(function (line) {
    var i = line.indexOf(':');
    if (i > 0) out[line.slice(0, i).trim().toLowerCase()] = line.slice(i + 1).trim();
  });
  return out;
}

function readResponse(xhr, done) {
  var type = xhr.responseType;
  try {
    if (type === '' || type === 'text') return done(xhr.responseText);
    if (type === 'json') return done(xhr.response === null ? null : JSON.stringify(xhr.response));
    if (type === 'blob' && xhr.response && typeof FileReader !== 'undefined') {
      var reader = new FileReader();
      reader.onload = function () { done(reader.result); };
      reader.onerror = function () { done('[blob body could not be read]'); };
      reader.readAsText(xhr.response);
      return undefined;
    }
    return done(xhr.response ? '[' + type + ' body]' : null);
  } catch (e) {
    return done('[body could not be read: ' + (e && e.message) + ']');
  }
}

/**
 * Patch XMLHttpRequest once. Options:
 *   enabled   default true; pass __DEV__ to be sure it never runs in release
 *   maxBody   characters kept per body, default 65536 (a cut is marked in the evidence)
 *   errors    also print uncaught JS errors (ARTEMIS_ERR lines), default true
 * Returns false when it did nothing.
 */
function installArtemisHttpLogger(options) {
  var opts = options || {};
  if (installed || opts.enabled === false) return false;
  var XHR = typeof XMLHttpRequest !== 'undefined' ? XMLHttpRequest : null;
  if (!XHR || !XHR.prototype) return false;
  installed = true;
  var maxBody = opts.maxBody || 65536;
  var proto = XHR.prototype;
  var open = proto.open, send = proto.send, setHeader = proto.setRequestHeader;

  proto.open = function (method, url) {
    this.__artemis = { method: String(method || 'GET').toUpperCase(), url: String(url), headers: {}, failure: null };
    return open.apply(this, arguments);
  };

  proto.setRequestHeader = function (name, value) {
    if (this.__artemis) {
      this.__artemis.headers[String(name).toLowerCase()] = MASKED_HEADERS.test(name) ? '<masked>' : String(value);
    }
    return setHeader.apply(this, arguments);
  };

  proto.send = function (body) {
    var xhr = this, info = xhr.__artemis;
    if (info && !info.sent) {
      info.sent = true;
      info.start = Date.now();
      info.body = cut(describeBody(body), maxBody);
      var fail = function (kind) { return function () { info.failure = kind; }; };
      xhr.addEventListener('error', fail('network error'));
      xhr.addEventListener('timeout', fail('timeout'));
      xhr.addEventListener('abort', fail('aborted'));
      var finished = false;
      // readyState 4 comes before the error / timeout / abort event, so the record waits one tick for it.
      xhr.addEventListener('readystatechange', function () {
        if (xhr.readyState !== 4 || finished) return;
        finished = true;
        var ms = Date.now() - info.start;
        setTimeout(function () { finish(ms); }, 0);
      });
      var finish = function (ms) {
        var status = xhr.status || 0;
        var resHeaders = parseResponseHeaders(xhr.getAllResponseHeaders && xhr.getAllResponseHeaders());
        readResponse(xhr, function (text) {
          var res = cut(text === undefined ? null : text, maxBody);
          emit({
            id: newId(), method: info.method, url: info.url, status: status, ms: ms,
            requestHeaders: info.headers,
            responseContentType: resHeaders['content-type'] || null,
            requestBody: info.body.text, requestBodyTruncated: info.body.truncated,
            responseBody: res.text, responseBodyTruncated: res.truncated,
            error: status === 0 ? (info.failure || 'no response') : null
          });
        });
      };
    }
    return send.apply(this, arguments);
  };

  var EU = typeof global !== 'undefined' ? global.ErrorUtils : undefined;
  if (opts.errors !== false && EU && typeof EU.getGlobalHandler === 'function') {
    var previous = EU.getGlobalHandler();
    EU.setGlobalHandler(function (error, isFatal) {
      try {
        var msg = (error && (error.stack || error.message)) || String(error);
        print(ERR_MARK + (isFatal ? 'fatal: ' : '') + String(msg).split('\n').slice(0, 3).join(' | ').slice(0, 500));
      } catch (e) { /* ignore */ }
      if (previous) previous(error, isFatal);
    });
  }
  return true;
}

module.exports = { installArtemisHttpLogger: installArtemisHttpLogger };
