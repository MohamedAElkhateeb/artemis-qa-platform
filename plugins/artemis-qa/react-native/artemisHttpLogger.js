/*
 * ARTEMIS HTTP logger for React Native (debug builds only).
 * Part of the artemis-qa plugin: https://github.com/MohamedAElkhateeb/artemis-qa-platform (MIT).
 *
 * Prints every HTTP call to the device log so the QA plugin can read it with `adb logcat`, the same way
 * PrettyDioLogger does for Flutter. It patches XMLHttpRequest, which React Native's fetch() and axios both
 * use. When the global fetch() does not run on XMLHttpRequest (Expo SDK 56 and later install their own
 * native fetch), it wraps fetch() as well. One call at app start covers all of them.
 *
 *   import { installArtemisHttpLogger } from './artemisHttpLogger';
 *   if (__DEV__) installArtemisHttpLogger();      // in index.js, after the import of 'expo' or 'expo-router/entry'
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
var fetchDepth = 0;              // > 0 while the global fetch() is running synchronously
var fetchUsedXhr = false;        // that fetch() call sent an XMLHttpRequest, which already logs it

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

function headersObject(h) {
  var out = {};
  var put = function (name, value) {
    out[String(name).toLowerCase()] = MASKED_HEADERS.test(name) ? '<masked>' : String(value);
  };
  try {
    if (!h) return out;
    if (typeof h.forEach === 'function' && !Array.isArray(h)) { h.forEach(function (value, name) { put(name, value); }); }
    else if (Array.isArray(h)) { h.forEach(function (pair) { put(pair[0], pair[1]); }); }
    else { Object.keys(h).forEach(function (name) { put(name, h[name]); }); }
  } catch (e) { /* ignore */ }
  return out;
}

function failureKind(err) {
  var name = err && err.name;
  if (name === 'AbortError') return 'aborted';
  if (name === 'TimeoutError') return 'timeout';
  return 'network error';
}

var TEXT_TYPES = /json|text|xml|x-www-form-urlencoded|javascript|graphql/i;

// Log a fetch() call that did not go through XMLHttpRequest (for example Expo's native fetch).
// The app's own promise and response are returned untouched; the body is read from a clone.
function logNativeFetch(input, init, promise, maxBody) {
  var start = Date.now();
  var isRequest = input && typeof input === 'object' && typeof input.url === 'string';
  var method = String((init && init.method) || (isRequest && input.method) || 'GET').toUpperCase();
  var url = isRequest ? input.url : String(input);
  var headers = headersObject((init && init.headers) || (isRequest && input.headers));
  var reqBody = cut(init && init.body !== undefined ? describeBody(init.body) : (isRequest ? '[Request body]' : null), maxBody);
  var record = function (status, type, text, failure) {
    var res = cut(text === undefined ? null : text, maxBody);
    emit({
      id: newId(), method: method, url: url, status: status, ms: Date.now() - start,
      requestHeaders: headers, responseContentType: type || null,
      requestBody: reqBody.text, requestBodyTruncated: reqBody.truncated,
      responseBody: res.text, responseBodyTruncated: res.truncated,
      error: status === 0 ? (failure || 'no response') : null
    });
  };
  promise.then(function (res) {
    var type = null;
    try { type = res.headers && typeof res.headers.get === 'function' ? res.headers.get('content-type') : null; } catch (e) { /* ignore */ }
    if (type && (/event-stream/i.test(type) || !TEXT_TYPES.test(type))) {
      return record(res.status, type, '[' + type + ' body not read]');
    }
    var copy = null;
    try { copy = res.clone(); } catch (e) { return record(res.status, type, '[body could not be read: ' + (e && e.message) + ']'); }
    copy.text().then(function (text) { record(res.status, type, text); },
      function (e) { record(res.status, type, '[body could not be read: ' + (e && e.message) + ']'); });
  }, function (err) {
    record(0, null, null, failureKind(err));
  });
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
 *   fetch     also wrap a global fetch() that does not use XMLHttpRequest, default true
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
    if (fetchDepth > 0) fetchUsedXhr = true;
    if (info && !info.sent) {
      info.sent = true;
      info.start = Date.now();
      info.body = cut(describeBody(body), maxBody);
      var fail = function (kind) { return function () { info.failure = kind; }; };
      xhr.addEventListener('error', fail('network error'));
      xhr.addEventListener('timeout', fail('timeout'));
      xhr.addEventListener('abort', fail('aborted'));
      var finished = false;
      // 'loadend' comes last, after load / error / timeout / abort, so the failure reason is already known.
      // Never listen to 'readystatechange' or 'progress' here: in React Native either one switches the native
      // request to incremental (chunked) delivery, which would change how the app's own requests run.
      xhr.addEventListener('loadend', function () {
        if (finished) return;
        finished = true;
        finish(Date.now() - info.start);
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

  var G = typeof globalThis !== 'undefined' ? globalThis : (typeof global !== 'undefined' ? global : null);
  var originalFetch = G && G.fetch;
  if (opts.fetch !== false && typeof originalFetch === 'function') {
    var wrapped = function (input, init) {
      fetchDepth += 1;
      fetchUsedXhr = false;
      var promise;
      try { promise = originalFetch.apply(this, arguments); } finally { fetchDepth -= 1; }
      // React Native's own fetch() sends an XMLHttpRequest synchronously, and that request is logged already.
      if (!fetchUsedXhr && promise && typeof promise.then === 'function') logNativeFetch(input, init, promise, maxBody);
      return promise;
    };
    Object.getOwnPropertyNames(originalFetch).concat(Object.getOwnPropertySymbols ? Object.getOwnPropertySymbols(originalFetch) : [])
      .forEach(function (key) {
        if (key === 'length' || key === 'name' || key === 'prototype' || key === 'arguments' || key === 'caller') return;
        try { Object.defineProperty(wrapped, key, Object.getOwnPropertyDescriptor(originalFetch, key)); } catch (e) { /* ignore */ }
      });
    try { G.fetch = wrapped; } catch (e) { /* a read-only fetch stays as it is */ }
  }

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
