# React Native: API evidence for artemis-flutter-qa

The QA skill reads every HTTP call from the device log. Flutter apps print it with PrettyDioLogger. A React
Native app prints it with `artemisHttpLogger.js`, in this folder. Add it to the **debug build** of the app;
the skill itself never edits app code.

## Add it (once, about 2 minutes)

1. Copy `artemisHttpLogger.js` (and `artemisHttpLogger.d.ts` for a TypeScript app) into the app, for
   example `src/debug/`.
2. Call it at the very top of `index.js`, before anything sends a request:

   ```js
   import { installArtemisHttpLogger } from './src/debug/artemisHttpLogger';
   if (__DEV__) installArtemisHttpLogger();
   ```

3. Set the project profile (`.qa/project.toml`):

   ```toml
   [project]
   framework = "react_native"

   [capture]
   adapter = "rn_http"
   ```

4. Install a debug build on the device, open a screen that loads data, and check:

   ```
   adb logcat -d -s ReactNativeJS:I | grep -c ARTEMIS_HTTP
   ```

   A number above 0 means it works.

## What it covers

- `fetch()` and axios, and any library built on them: in React Native both run on `XMLHttpRequest`, which
  the logger patches once. Expo apps too.
- Method, URL, status, time, request headers, request and response bodies (65536 characters each by
  default, a cut is marked), and the reason a call failed: `network error`, `timeout` or `aborted`.
- Uncaught JS errors, and error lines of the `ReactNativeJS` tag, are reported as JS errors.
- The `Authorization`, cookie and API-key header values are masked in the app. Bodies, URLs and the other
  headers are redacted on the computer before anything is saved (`scripts/redact.py`).

## Limits

- Debug builds only. Keep the `if (__DEV__)` guard: the logger prints request and response bodies.
- Calls made by native code (a native SDK's own networking) and WebSockets are not seen.
- A very busy screen can overflow the device log buffer. The skill then reports the call as incomplete
  rather than guessing; `adb logcat -G 16M` enlarges the buffer.
- Options: `installArtemisHttpLogger({ maxBody: 32768, errors: false })`.
