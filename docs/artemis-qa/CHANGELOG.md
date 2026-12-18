# Changelog

## 1.2.0 — 2026-12-18

Fewer tokens per test step. Profiles, analyses, test cases, reports and the Flutter and React Native
capture are unchanged; no project is re-analysed.

- **Compact hierarchy (N9, T12 improved):** each step reads `artemis-adb get_ui_hierarchy(compact=true)`:
  one line per element that has text, content-desc, hint, resource-id or a flag, with pixel bounds and
  its index in the full list. The full JSON is read only when a compact line is not enough. On a
  synthetic 58-element screen the hierarchy is about 2,200 characters instead of about 32,700.
- While a screen is loading, the re-checks use the compact hierarchy alone; the screenshot is taken
  once the screen has settled. Evidence screenshots are unchanged.
- New rule: judge from the screenshot what only the screen shows (images, colours, layout, text drawn
  without an accessibility label); text missing from the hierarchy does not prove it is missing.
- Needs ARTEMIS custom-1.1.0 (ARTEMIS-CUSTOM-0004). With an older ARTEMIS, `compact` is ignored and
  the full JSON comes back, which the rules accept, so nothing breaks before the engine is updated.

## 1.1.1 — 2026-12-18

React Native logger fixes. Nothing changes for Flutter projects, profiles, rules or reports.

- **Expo SDK 56 and later:** Expo installs its own native `fetch()`, which does not run on
  `XMLHttpRequest`, so 1.1.0 missed every `fetch()` call in those apps (axios calls were still logged).
  The logger now wraps a global `fetch()` that does not send an `XMLHttpRequest`, reads the response from a
  copy, and never logs a call twice. `installArtemisHttpLogger({ fetch: false })` turns it off. In an Expo
  app, call the logger after the import of `expo` or `expo-router/entry` (see `react-native/README.md`).
- **No change to the app's requests:** 1.1.0 listened to `readystatechange`, which in React Native switches
  the native request to chunked (incremental) delivery. The logger now listens to `loadend` only, so the
  app's requests run exactly as without it.
- Checked against React Native 0.76's own `XMLHttpRequest`, `whatwg-fetch` 3.6.20 and axios 1.19, with a
  stand-in for the Android networking module: the same ten calls (success, 500, timeout, refused,
  aborted, 204) give identical app results and identical native request options with and without the
  logger, and `rn_http` parses all of them. New unit tests cover the native `fetch()` wrapper and the
  JS error hook.

## 1.1.0 — 2026-12-18

**Renamed:** the plugin `artemis-flutter-qa` is now `artemis-qa` (install id `artemis-qa@artemis-platform`),
and its skill `flutter-qa` is now `mobile-qa` (`/artemis-qa:mobile-qa`). Folders: `plugins/artemis-qa/`,
`docs/artemis-qa/`. Project profiles, approvals, catalogs and runs are kept in the project and need no
change. Entries below 1.1.0 keep the old names.

React Native support. Flutter projects need no change: a profile without `project.framework` is a
Flutter profile, and `rules-version` stays 1, so no project needs re-analysis.

- **App logger** `react-native/artemisHttpLogger.js` (+ `.d.ts`, `README.md`): one call in the app's debug
  build patches `XMLHttpRequest`, so it records `fetch()` and axios calls. It prints each call to logcat in
  parts (Android cuts long lines; an emoji is never split), masks authorization, cookie and API-key headers,
  records why a call failed (`network error`, `timeout`, `aborted`) and prints uncaught JS errors.
- **Capture adapter** `scripts/capture/rn_http.py`: joins the parts, redacts JSON bodies by key name, and
  writes the same `api.json` / `api.log` as the Flutter adapter, so every report works unchanged. JS errors
  go to `app_errors`. A call with missing log parts is reported, never guessed.
- **Profile:** `project.framework` (`flutter` default, or `react_native`); `capture.adapter` accepts
  `rn_http`, and `qa_profile.py check` refuses an adapter that does not match the framework.
- **Owner:** `React Native` is a valid owner. `run_env.json` records the framework and `append_result.py`
  refuses the other framework's owner. Reports show "React Native issue"; Shared reads "Backend + app".
- **Discovery** finds React Native apps (`package.json` with `react-native`, an `android/` folder or an Expo
  `app.json`): versions, application id (Gradle or Expo), axios and other HTTP libraries, hosts and endpoints
  from JS/TS sources, and screen names. `node_modules`, `android` and `ios` are skipped.
- `redact.py`: new `redact_json`; `redact_capture` and `--fix` handle `app_errors`.
- Tests: `tests/test_rn_http.py` (22). Its log fixture was recorded from the real logger running against a
  real `XMLHttpRequest` in Chrome, with axios 1.x. Not yet run on a React Native app on a device.

## 1.0.3 — 2026-12-17

Security fix: captured API evidence could still hold secrets. No testing rule, status, schema or profile
key changed; `rules-version` stays 1, so projects need no re-analysis.

- **What leaked** into `api.json` / `api.log` (and from there into reports and the Postman collection):
  the rest of a long token that PrettyDioLogger wraps over several lines (refresh tokens, JWTs); tokens in
  URL query parameters; the words of a password after its first space; `apiKey`, `client_secret`,
  `sessionId` and similar keys; lists of tokens.
- **Fix:** new `scripts/redact.py`, used by the capture adapter. A wrapped value is judged as a whole, a
  secret is recognised by its key name or shape, and URLs and kept headers are covered. `null`, `true`,
  `false` and empty values stay visible, because they are evidence.
- `build_final_report.py`, `build_postman.py` and `api_query.py` redact again when they read a capture, so
  runs captured by an older version are covered when their reports are rebuilt.
- **Runs captured before 1.0.3:** `redact.py <runs.dir>` lists the captures that still hold a secret
  (values are never printed); `--fix` rewrites them. Rebuild their reports, and renew any real token that
  was shared in one.
- Known limits are stated at the top of `redact.py`.
- Tests: `tests/test_redact.py` (17 tests, 211 in total).

## 1.0.2 — 2026-12-15

Public release. No script, schema, template, testing rule, status or report format changed;
`rules-version` stays 1 (the reference change is editorial), so projects need no re-analysis.

- `.claude-plugin/plugin.json`: author Mohamed A. Elkhateeb, `homepage` and `repository`
  <https://github.com/MohamedAElkhateeb/artemis-qa-platform>, license MIT; `LICENSE` added to the plugin.
- `README.md`: install from the public repository; license section.
- `references/01-install.md` (editorial row added) and `skills/flutter-qa/SKILL.md`: neutral wording.
- Guard test `test_no_former_repository_references`: `plugin.json` must name the GitHub repository,
  and no plugin file may contain a `dev.azure.com` URL.

## 1.0.1 — 2026-12-13

Fix release after the move into the artemis-platform monorepo. No script, schema, template, testing
rule, status or report format changed; `rules-version` stays 1 (the reference change is editorial),
so projects need no re-analysis.

- `.claude-plugin/plugin.json`: `homepage` and `repository` point to artemis-platform (they named the
  former standalone repository, which was deleted on 2026-12-13).
- `README.md`: install from the `artemis-platform` marketplace (`artemis-flutter-qa@artemis-platform`)
  together with `artemis-setup`; correct locations of the install and usage guides; 194 tests.
- `references/01-install.md` (editorial row added): install id `artemis-flutter-qa@artemis-platform`;
  section 2 (stage 1) installs and registers ARTEMIS with the `artemis-setup` plugin
  (`/artemis-setup:setup`, `/artemis-setup:verify`) and keeps the manual `claude mcp add`
  registration only as a fallback, so Claude no longer registers the servers by hand next to
  setup's entries.
- New guard test `test_no_former_repository_references` (194 tests): no plugin file may name a
  deleted repository or install id, and `plugin.json` must name artemis-platform. With the 1.0.0
  files it fails on the README, `plugin.json` and `01-install.md`.

Users: `claude plugin marketplace update artemis-platform`, then
`claude plugin update artemis-flutter-qa@artemis-platform`, and restart Claude Code.

Validated: self-test 194/194 `OK`; golden diff of the report scripts against the M0 reference 9/9;
strict validation; repository gate. Not run: the skill in an interactive session; any device.

## Documentation — 2026-12-13 (plugin unchanged, still 1.0.0)

Repository documentation only; nothing under `plugins/artemis-flutter-qa/` changed, so installed copies
are identical and no update is needed.
- `README.md`: "What you need" and "What you get" sections; new files listed.
- `COLLEAGUE-QUICKSTART.md`: existing-catalog vs generated-catalog test-case IDs, with actual output
  from the fixture (C.5); exit-code table (F).
- New `MAINTAINING.md`: release cycle for a new plugin version.
- New `docs/ARTEMIS-Flutter-QA-Colleague-Guide-AR.pdf`: Arabic guide for the team.
- `.gitattributes`: PDF files are binary (no line-ending conversion).

## 1.0.0 — 2026-12-13

First release as a Claude Code plugin marketplace. The skill's behaviour (Core rules version 1) is
unchanged from the colleague handover package of 2026-12-13; the report scripts produce
byte-identical output to the reference runs.

Packaging
- Marketplace `artemis-flutter-qa` with the plugin `artemis-flutter-qa` (display name "ARTEMIS
  Flutter QA"). Skill moved to `skills/flutter-qa/SKILL.md`; invoked as
  `/artemis-flutter-qa:flutter-qa`; `disable-model-invocation: true` kept.
- `SKILL.md` resolves the Core as `${CLAUDE_PLUGIN_ROOT}` and runs scripts from the project root; the
  plugin folder is read-only — all QA data stays in the project.
- `references/01-install.md`: plugin install and self-test (editorial; rules version stays 1).
- New repository docs: `README.md`, `INSTALL.md`, `COLLEAGUE-QUICKSTART.md`, `COLLEAGUE-TRIAL.md`
  (adapted from the handover package), `LICENSE`, `MANIFEST.sha256`.

Fixes
- Guard test `test_no_project_specific_terms`: generic environment / infrastructure labels built only
  from generic parts (for example `uat-api`, `qa-api-v2`, `cms`) are no longer treated as project
  terms. Distinctive values (app id parts, display name, company domains, tenant header) are still
  detected. Regression tests: `tests/test_guard_terms.py`.
- Test-case ID format: `templates/project.toml` and `schemas/project.schema.json` now describe the
  format `catalog_lint.py` enforces, `<id_prefix>-TC-NNN` (e.g. `EX-TC-001`); the template's example
  prefix is `EX`. Regression tests: `tests/test_id_format.py`.

Upgrade note for projects that used the handover copy under `.claude/skills/flutter-qa/`: remove that
copy after installing the plugin. Because the profile template changed, the first `changes.py` run after the
switch reports a changed template (`project.toml`) and asks for one full re-analysis; that is expected.

Validated: Windows 11, Python 3.13, git 2.56, Claude Code 2.1.346 — 193 unit tests, golden diff,
isolated install. Not run: device end-to-end from the installed plugin, a colleague's machine,
macOS / Linux, Python 3.11 / 3.12.
