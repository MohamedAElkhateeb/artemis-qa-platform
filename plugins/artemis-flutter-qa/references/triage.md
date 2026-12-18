# Triage: who owns a failure

rules-version: 1

Generic procedure. Project-specific examples (real endpoints, fields, decision IDs) live in the
project package: `<package>/triage-examples.md`, when it exists. Owner and severity vocabularies are
in `statuses.md`.

In this file **Flutter** names the app-side owner. For a React Native project (`project.framework =
"react_native"`) write `React Native` instead; an app exception is then a JS error (`app_errors` in
`api.json`) rather than a Flutter error. The decision rules are the same.

Decide **after** reading the parsed API evidence of the failing test case (`evidence/<TC>/api.json`)
for the request that belongs to the failing step, not a request that merely happened near the
screen. Quote the deciding evidence in `triage_reason`: `METHOD path -> status` and the response
field.

| # | What the evidence shows | Owner | Generic example |
|---|---|---|---|
| 1 | The expected request was **never sent** | Flutter | system Back leaves a flow and the next-step request is never called |
| 2 | Request sent to the **wrong endpoint / method**, or with wrong / missing parameters vs the requirement or the User Flow | Flutter | wrong id, stale argument |
| 3 | Correct request, response **5xx** | Backend | server error |
| 4 | Correct request, **4xx** where the requirement says the action succeeds | Backend | a details request returns 400 |
| 5 | Correct request, **2xx but data breaks a requirement**: required field `null` / empty, wrong status, wrong price, missing item | Backend | `result: null` where a list is required |
| 6 | 2xx with a value **not translated** although the language header is correct | Backend | an English status name with an Arabic language header |
| 7 | A **server-driven step / flow engine** does not return the documented next step | Backend | the step after a questionnaire skips a documented step |
| 8 | Correct 2xx with correct data, but the **UI shows something else** (old data, wrong field, missing field) | Flutter | details of the previous item while loading |
| 9 | Error returned correctly, but the **UI shows no / wrong message**, a blank screen, or a raw translation key | Flutter | blank screen, a raw key on screen |
| 10 | The app reads a field that an approved decision says not to use | Flutter | shows a top-level message where the decision names a nested one |
| 11 | Flutter exception in the log after a valid response | Flutter | `type 'Null' is not a subtype` |
| 12 | Request times out / takes over 5000 ms | Backend (performance), unless the client timeout is shorter than allowed | |
| 13 | API contract and client usage disagree, and both sides are partly right | Shared | state each side's part separately |
| 14 | The requirement is missing, incomplete, or two sources conflict | Product | add to `ambiguities`; status BLOCKED with the reason |
| 15 | Device offline, app not installed, account invalid, ADB lost, test data missing | Environment | not a product bug |
| 16 | 2xx with a **well-formed image URL** (`https://host/...`), but the screen shows the app's **fallback image / placeholder** or nothing | Flutter | the client rewrote or dropped a valid URL |
| 17 | The image URL in the response is **null, empty or malformed** (no scheme, backslashes, wrong host) | Backend | `imageUrl: null`, `"Files\\a.png"` |

**Image fallback:** many apps show a fallback image (often the app logo) when an image is empty or
fails to load, so a broken image looks like a normal screen and leaves no exception in the log. Read
the URL in the response first: row 17 if it is bad, row 16 if it is good.

**Never:**

- Call it Flutter only because the screen shows an error. Check the endpoint first.
- Call it Backend only because the user sees a wrong result. Check the response first.
- Treat missing data in a test environment as a Flutter bug.

**Split ownership:** when the root cause is Backend and the app also handles it badly (rows 5 and 9
together), record **two** results. The Backend one carries the root cause; the Flutter one covers
the handling. Link them in `related_ids`.

**Environment:** record the environment name from the run (the profile's target) for every API line.
Name two environments only when both were actually exercised.

## Severity

| Severity | Meaning |
|---|---|
| Critical | Blocks a core flow (for example login, booking, contract creation, payment, visits) or loses data. Usually also `cycle_blocker: true`. |
| Major | A requirement is broken but there is a workaround. |
| Minor | Text, cosmetic, or non-blocking. |
| Low | Accepted by the report scripts for sorting only; the previous skill gave it no meaning. Use it only when the project's approved decisions define it. |

**Cycle blocker** (`cycle_blocker: true`): a confirmed FAIL or BLOCKED that stops the scenario from
being completed or accepted. Never set it on a NEEDS MORE EVIDENCE result.

## Changelog

| rules-version | Date | Change | Kind |
|---|---|---|---|
| 1 | 2026-12-10 | Generic version (M3) of the previous project triage: same 17 rows, rules and severities; project examples moved to the project package; Low documented as sort-only. | semantic |
