# ARTEMIS onboarding — Flutter QA with Claude Code

English first. **The Egyptian Arabic version follows below: "الدليل بالمصري".**

---

## 1. What ARTEMIS is

- **Claude is the test brain** (plans, decides, checks, reports). **ARTEMIS is the device layer**: it
  sees the Android screen and taps, swipes and types through two MCP servers, `artemis` and
  `artemis-adb`.
- Everything comes from one repository and one Claude Code marketplace, **artemis-platform**:
  - `artemis-setup` (plugin): installs a pinned ARTEMIS release, registers both MCP servers,
    verifies, updates, rolls back, uninstalls.
  - `artemis-flutter-qa` (plugin): Flutter QA on Android — test cases from your requirement
    documents, executed on your phone, with screen and API evidence and a QA report.
- **No LLM / Gemini key is needed.** Do not create one.

## 2. Before you start

| Requirement | Check with |
|---|---|
| Windows 10 or 11 (macOS / Linux not supported yet) | — |
| Claude Code **CLI** — required, also if you use Claude Desktop | `claude --version` |
| Git for Windows, with read access to the artemis-platform repo on Azure DevOps | `git --version` |
| uv | `uv --version` |
| A **system** Python 3.13 or 3.12 — setup always uses it, never uv's own Python (Smart App Control blocks that) | `python --version` |
| Android platform-tools (`adb`) on `PATH`, for device testing | `adb version` |

Sign in to Azure DevOps once in a terminal (Claude Code cannot answer a sign-in prompt). It must
print a `refs/heads/main` line:

```
git ls-remote https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform
```

**Where to type what:** commands that start with `claude`, `git`, `uv`, `python` or `adb` go in a
**terminal** (PowerShell or Command Prompt). Commands that start with `/` go **inside a Claude Code
session**.

## 3. Install and verify (about 10 minutes)

In a terminal:

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform
claude plugin install artemis-setup@artemis-platform
claude plugin install artemis-flutter-qa@artemis-platform
```

Restart Claude Code. Then, inside Claude Code:

```
/artemis-setup:check
/artemis-setup:setup
```

`check` changes nothing. `setup` shows you its plan first, then installs the pinned ARTEMIS release
under `%LOCALAPPDATA%\artemis-setup` and registers `artemis` and `artemis-adb`. If you already have a
registration with those names that the plugin did not create, Claude asks you before replacing it.

Restart Claude Code again, then:

```
/artemis-setup:verify
```

Every line must say PASS. In a terminal, `claude mcp list` must show `artemis` and `artemis-adb`
connected.

## 4. Connect your phone

1. On **your own** Android phone: Settings → About phone → tap **Build number** seven times, then
   Developer options → turn on **USB debugging**.
2. Connect it by USB (or start an emulator) and accept **"Allow USB debugging?"** on the phone.
3. In a terminal, `adb devices` must list the phone with state `device`:
   - `unauthorized` → unlock the phone and accept the prompt (replug the cable if it does not appear);
   - `offline` or not listed → replug, try a data cable or another USB port.
4. **Unlock the phone yourself** — ARTEMIS never wakes or unlocks a device.
5. In Claude Code, ask: "call artemis-adb list_devices". Your phone must show state `device`.

## 5. Your first QA run on a Flutter project

**First, the app build must log HTTP.** Install a debug / test build that logs every HTTP call
through **PrettyDioLogger** (package `pretty_dio_logger`) to logcat, with request headers and bodies on. The QA plugin reads that log for
API evidence and to detect which backend environment the build talks to, so a build that calls
production is stopped. Check it: use a screen that calls the backend, then in a terminal:

```
adb logcat -d -s flutter | findstr /C:"Request" /C:"Response"
```

You must see PrettyDioLogger `Request` / `Response` lines. The log can contain tokens: never paste
it into a chat or a ticket.

Then open Claude Code **in the root of your Flutter project** (a git repository) and run:

```
/artemis-flutter-qa:flutter-qa
```

The first time, Claude onboards the project once:

1. read-only discovery (apps, hosts, documents, `.env` files by key name only);
2. a project profile `.qa/project.toml` that **you** confirm — above all, which backend hosts are
   test environments and which are production;
3. the run folder (for example `qa/`) must be git-ignored; Claude asks before editing `.gitignore`;
4. your User Flow / Business Logic documents and test-case catalog, indexed, and the requirement
   statements approved by you (section 8).

Then each run: you approve the scope and any data changes, Claude passes the device gate, executes
with screen and API evidence, and writes the QA report.

## 6. What you get after a run

Everything from one run is in one folder, `qa/run-YYYY-MM-DD-<env>` (`qa` is the template's default; yours is `[runs] dir` in your profile). Claude builds every report with the plugin's scripts from `results.json` and the evidence. Never
edit a report by hand: the data is fixed and the report rebuilt.

```
qa/run-YYYY-MM-DD-<env>/
├── <name_prefix>_Final_QA_Report_<ENV>_<date>.html
├── <name_prefix>_Final_QA_Report_<ENV>_<date>.html.check.json
├── results.json
├── run_env.json
├── device_state.json
├── scope.md
├── report/
│   ├── summary.html
│   ├── <suite>.html
│   └── validation.json
├── evidence/
│   ├── ENV-CHECK/
│   └── <TC-ID>/
│       ├── *.png / *.jpg
│       ├── api.json
│       └── api.log
├── Postman/
│   ├── <ENV>_Failed_Requests.postman_collection.json
│   └── README.md
└── perf/
    ├── perf.json
    └── perf-report.html
```

### The QA report — for you, the team and your manager

| File | What it is for |
|---|---|
| `<name_prefix>_Final_QA_Report_<ENV>_<date>.html` | **The one file to send.** Self-contained: it opens anywhere, screenshots included. Cycle blockers first, then totals per suite, coverage and pass rate, then every FAIL with its defect, owner, severity, the expected result quoted from the approved requirement, the actual result and the evidence. |
| `….html.check.json` | The checks the builder ran on that report, each OK or FAIL with the reason. A failed check ends the build with an error. |
| `report/summary.html`, `report/<suite>.html` | The detailed report: a summary page and one page per suite. |
| `report/validation.json` | The report validation: errors must be 0; warnings name run fields that were not filled. |

### Evidence — why each test case passed or failed

| File | What it is for |
|---|---|
| `evidence/<TC-ID>/*.png / *.jpg` | The screens behind the verdict of that test case. |
| `evidence/<TC-ID>/api.json`, `api.log` | The API calls made during that test case: method, URL, status, time in ms, kept headers and bodies. Redacted: Authorization / bearer values, JWTs and password / otp / token fields are removed. |
| `evidence/ENV-CHECK/` | The calls at the start of the run that show which backend environment the build talks to. |

### Run data

| File | What it is for |
|---|---|
| `results.json` | The single source of every report: environment, build, test cases, defects. |
| `run_env.json` | The detected environment and hosts. |
| `device_state.json` | The device that was verified for the run. |
| `scope.md` | The scope and the data changes (mutations) you approved. |

### Postman — for the Backend team

| File | What it is for |
|---|---|
| `Postman/<ENV>_Failed_Requests.postman_collection.json` | The calls the Backend team should look at: every call that returned an HTTP error or no response, and every call behind a FAIL, BLOCKED or NEEDS MORE EVIDENCE test case whose owner is Backend, Shared or not decided yet — including HTTP 200 responses with wrong business data. Each request carries the method, path, captured headers and body, the captured response, the test case IDs, expected vs actual and the defect. |
| `Postman/README.md` | How to review it: the list of requests, the Backend defects covered, what was left out and why, and the safety rules. |

**To read, not to run.** Do not use the Collection Runner or monitors. Requests marked **DO NOT
SEND** changed data during the run. The Authorization header is included disabled
(`Bearer {{accessToken}}`); set your own test token only locally, and never point it at production.
Claude never sends the collection, and refuses to build it for a production or unknown host. A run
with no failed calls gives an empty collection (`0 requests, 0 folders`).

### Performance — only if you ask for it

Ask Claude for the performance report of the run; the name of whoever authorized it is printed in the report.

| File | What it is for |
|---|---|
| `perf/perf-report.html` | Every API call rated FAST (≤ 2000 ms), MEDIUM (≤ 5000 ms), SLOW (> 5000 ms) or NOT MEASURED, and per endpoint the min / median / max time. |
| `perf/perf.json` | The same results as data. |

Screen-load and navigation time are not measured. A SLOW call is a finding, not a FAIL: it never
changes a QA verdict, never appears in the QA report and causes no extra API call or device command.

Before a run you also get `.qa/readiness/readiness-report.md`: which test cases are READY, what
blocks the others, and one question per blocking item.

## 7. Reading the results: status, owner, severity

### Result status of each test case

| Status | Meaning |
|---|---|
| PASS | Matches the quoted expected result; screen and API both checked. |
| FAIL | Contradicts the approved requirement, with screen + API / code evidence. |
| BLOCKED | Could not reach or finish the step (an earlier failure, the environment, a requirement not ready). |
| NEEDS MORE EVIDENCE | Something looks wrong, but the evidence cannot prove who or what. |
| NOT TESTED | The state the test case needs did not exist during the run. |
| NOT APPLICABLE | A conditional step the app did not present. |
| NOT RUN | In scope, but not executed (for example waiting for approval). |

Pass rate = PASS ÷ (PASS + FAIL). Coverage = (PASS + FAIL) ÷ test cases in scope. BLOCKED, NOT
TESTED, NOT RUN and NEEDS MORE EVIDENCE are always shown separately.

### Backend or Flutter? Who owns a failure

For every FAIL, Claude decides who has to fix it **after** reading the API evidence of the failing
step (`evidence/<TC-ID>/api.json`) — the request that belongs to that step, not one that merely
happened near the screen. The report quotes the deciding evidence: `METHOD path -> status` and the
response field.

| What the evidence shows | Owner |
|---|---|
| The expected request was never sent | Flutter |
| The request went to the wrong endpoint or method, or with wrong or missing parameters | Flutter |
| Correct request, response 5xx | Backend |
| Correct request, 4xx where the requirement says the action succeeds | Backend |
| Correct request, 2xx but the data breaks a requirement (required field `null` / empty, wrong status, wrong price, missing item) | Backend |
| 2xx with a value not translated although the language header is correct | Backend |
| A server-driven step / flow engine does not return the documented next step | Backend |
| Correct 2xx with correct data, but the screen shows something else (old data, wrong or missing field) | Flutter |
| Error returned correctly, but the screen shows no or a wrong message, a blank screen or a raw translation key | Flutter |
| The app reads a field that an approved decision says not to use | Flutter |
| A Flutter exception in the log after a valid response | Flutter |
| The request times out or takes over 5000 ms | Backend (performance), unless the client timeout is shorter than allowed |
| The image URL in the response is good, but the screen shows the fallback image or nothing | Flutter |
| The image URL is `null`, empty or malformed | Backend |
| The API contract and the app's usage disagree, and both sides are partly right | Shared — each side's part is stated |
| The requirement is missing, incomplete, or two sources conflict | Product |
| Device offline, app not installed, account invalid, ADB lost, test data missing | Environment — not a product bug |

- Never Flutter only because the screen shows an error: the endpoint is checked first.
- Never Backend only because the user sees a wrong result: the response is checked first.
- Missing data in a test environment is never a Flutter bug.
- Root cause in the Backend and the app also handles it badly → **two** results, one Backend (the
  root cause) and one Flutter (the handling), linked to each other.
- A FAIL never has the owner Unknown: when the evidence cannot prove who, the result is NEEDS MORE
  EVIDENCE.

### Severity

| Severity | Meaning |
|---|---|
| Critical | Blocks a core flow (for example login, booking, contract creation, payment, visits) or loses data. |
| Major | A requirement is broken, but there is a workaround. |
| Minor | Text, cosmetic, or non-blocking. |

A **cycle blocker** is a confirmed FAIL or BLOCKED that stops the scenario from being completed or
accepted; the final report lists cycle blockers first.

### What every FAIL in the report contains

- the steps to reproduce, from the entry screen;
- the expected result quoted from the approved requirement, and the actual result as seen on screen;
- a screenshot of the failing state, taken at the moment of failure;
- the API line with the response excerpt (data or server problems), or the code location
  `file:line` with what it does (app-side problems);
- the owner and the severity;
- the requirement and decision IDs.

### Example: how a FAIL looks in the final report

This is real output of the plugin, not a drawing: the plugin's own report test renders it from
made-up data (an app called **Example** on `example.net`, two test cases). Parts of the report are
cut where you see `⋯`, and the screenshot is a placeholder. The report labels stay in English,
exactly as the report prints them.

```text
Example — Final QA report — UAT — 2026-01-02
⋯ run details: app, build, device, environment, account, run window ⋯
Report check PASSED: 2 screenshots (each once), 2 API calls in full (+0 listed by URL),0 logs; results validation 0 errors.

Summary — UAT run
1 Pass | 1 Fail | 0 Blocked | 0 Needs More Evidence | 0 Not Tested | 0 Not Applicable | 0 Not Run
Execution coverage   100%   (PASS + FAIL) ÷ in scope
Pass rate            50%    PASS ÷ (PASS + FAIL)
No confirmed cycle blockers.

Test case | Scenario        | Result | Issue category | Defect
TC-01     | Login works     | PASS   | —              |
TC-02     | Item list loads | FAIL   | Backend issue  | DEF-1

⋯ Test cases → Items ⋯
TC-02 — Item list loads                               [FAIL] [Backend] [Major]
Rule / decision: BL-2 · Issue category: Backend issue
  • DEF-1 — Item list result is null · Backend · Major
Preconditions
  Logged in.
Steps
  1. Open Items
Expected (from the rule)
  Items are listed.
Actual
  Empty screen; result is null.
Reason
  GET /api/v1/Items -> 200 with result null (row 5).
Screenshots
  [screenshot embedded here]  TC-02 — Empty item list.  TC-02/screen.png
API evidence
  GET /api/v1/Items → 200
  GET https://uat-api.example.net:8001/api/v1/Items  200  900 ms · TC-02/api.json #1
  Headers: Accept-Language: ar
  Response body
  { "success": true, "result": null }
Evidence files
  qa/run-2026-01-02-uat/evidence/TC-02/screen.png
  qa/run-2026-01-02-uat/evidence/TC-02/api.log
```

How to read it:

- **The tiles and the two rates** are the run summary: pass rate = PASS ÷ (PASS + FAIL),
  coverage = (PASS + FAIL) ÷ in scope.
- **FAIL · Backend · Major** are the status, the owner and the severity. Backend, because the
  request was correct and the response was 2xx with a required field `null` (the owner table above).
- **Rule / decision: BL-2** is the approved requirement the expected result was quoted from. A test
  case never invents its expected result.
- **Reason** quotes the deciding API evidence in the form `METHOD path -> status` plus the bad field.
- **API evidence** shows the captured call: full URL, status, time, headers and the response body,
  with secrets redacted.
- **Evidence files** are the paths inside the run folder, so anyone can open the original screenshot
  and log.
- Because the owner is Backend, the same call also goes into the run's Postman collection, for the
  Backend team to read (never to run).

## 8. Your User Flow and Business Logic documents

> Expected results come only from statements a person approved — never from what the app does today.

### What this sentence means

Every test case compares two things:

- **Actual** — what really happened on the screen and in the API.
- **Expected** — what **should** happen.

The plugin insists that the Expected comes from a **written document that a person approved**. Not
from the code, and not from Claude watching the app and writing down what it saw.

### Why? A simple example

Say the app has a bug: the Orders screen shows the **oldest** order first.

| Where the Expected came from | Result |
|---|---|
| Claude watched the app and wrote "orders are shown oldest first" | The test is **PASS** — the bug passes as correct ✗ |
| The approved document says `ORD-01`: orders are shown newest first | The test is **FAIL** — the bug is caught ✓ |

If the Expected were taken from the app itself, every test would always pass and QA would be
pointless.

### The documents the plugin reads

| Document | Says | Example |
|---|---|---|
| **Business Logic** | **what must be true**: rules, validations, calculations, permissions, states, messages | "An order in status New can be cancelled; the app asks for confirmation first." |
| **User Flow** | **where the user goes and how**: the order of screens, buttons, Back | "Home → tap Orders → Orders list" |
| Decisions (optional) | a later decision that changes an earlier statement | "`DEC-01` changes `ORD-02`" |
| The code / the app today | the current implementation only | **never an Expected** |

### What a statement is

A statement is one rule with a fixed ID:

```
- **ORD-01** The Orders screen lists the customer's orders, newest first, 20 per page.
- **ORD-04** A cancellation fee applies after 24 hours. The fee amount is TBD.
```

The rules the plugin checks:

- **Markdown files (`.md`) only.** Word, PDF or wiki pages are not read.
- **The ID comes first on its line.** `- **ORD-01** …`, `## UF-01 Open orders` and `| ORD-01 | … |`
  define it; `- Rule ORD-01: …` only cites it.
- **One rule per block** — a heading with its text, a table row or a list item. The whole block is
  what gets approved.
- **Each ID is defined once.** Defined in two different files, it is CONFLICTING.
- **No `TBD` / `TODO` / `to be confirmed`.** A statement with one of them is PARTIAL, even when
  approved. That is why `ORD-04` above cannot give an Expected.

### What "a person approved" means

- A person allowed to approve requirements (for example the product owner) approves **each ID on its
  own**, for example "ORD-01 approved".
- Claude writes one row per ID in `.qa/approvals.md`, with a **hash** of the statement's text.
- "Everything is approved" or "ORD-01 to ORD-10" is **not accepted**.
- A line "Status: approved" inside the document is **not** an approval for the plugin.
- If someone **edits** the statement after the approval, its hash changes, the approval is outdated
  and has to be given again.

### Before the run: the readiness gate

Before Claude touches the phone, the plugin gives every statement a status:

| Status | Meaning |
|---|---|
| **READY** | approved, text unchanged, no TBD, no conflict |
| PARTIAL | contains TBD or a similar placeholder |
| MISSING | a test case cites an ID that no registered document defines |
| CONFLICTING | the ID is defined in two files |
| OUTDATED / UNKNOWN APPROVAL | not approved, or edited after the approval |

**A test case that cites a statement that is not READY is BLOCKED and is not run.** If a decision
such as `DEC-01` changes `ORD-02`, a test of `ORD-02` also needs `DEC-01` to be READY.

Claude shows you what is missing as a question. This is the plugin's example project before any
approval:

```
test cases 3: READY 0, BLOCKED 3; requirements READY 0, PARTIAL 0, MISSING 0, CONFLICTING 0, OUTDATED/UNKNOWN APPROVAL 4; NOT APPLICABLE 0
Q (needed by 1, alone unblocks 1): Approve ORD-01 (bl, docs/business-logic.md:7, hash bc36c7d26245) as a requirement? (no approval record)
```

### Where you see it in the report

In the report example in section 7:

- **Expected (from the rule)** is quoted word for word from the approved statement.
- **Rule / decision: BL-2** is the ID it came from.

So every FAIL leads back to one line in a document a person approved, and nobody can ask "who said
this should happen?".

### No documents yet?

- Claude can draft the statements of **one feature at a time** from the code, the app and the API
  calls.
- Every draft row is marked with where it came from (for example OBSERVED from code), or is a
  question for Product.
- The draft is **not a requirement** until a person approves it, ID by ID. So the idea still holds:
  what was taken from the app needs a person to say "yes, this is correct" first.
- A document written from the code is registered with `status_hint = "observed"` in
  `.qa/project.toml`. It can guide the test **steps**, but never gives an Expected.

### Your checklist

1. Write the Business Logic and the User Flow in **Markdown**, every rule with an **ID first on its
   line**.
2. Remove any **TBD** from the rules you want tested.
3. Register the files in `.qa/project.toml` with their `id_patterns`.
4. Have the product owner approve **each ID on its own**.
5. After you edit a document, **approve again**.

Full guide, with examples: `docs/WRITING-USER-FLOW-AND-BUSINESS-LOGIC.md` (Arabic:
`docs/WRITING-USER-FLOW-AND-BUSINESS-LOGIC.ar.md`) in the artemis-platform repo.

## 9. What a test case looks like

Every test case checks approved statements and cites their IDs. A test case that cites no
requirement ID is BLOCKED. The test-case ID stays the same everywhere: the evidence folder, the
results and the report.

**Your existing catalog** is registered read-only; Claude never edits or renames it. Two formats
work — a heading with a field table, or one table row per case:

```markdown
### TC-ORD-001 — Orders list loads

| Field | Value |
|---|---|
| Requirements | ORD-01 |
| Steps | 1. Open Orders |
| Expected | Orders are listed newest first. [ORD-01] |
```

```markdown
| ID | Title | Refs |
|---|---|---|
| TC-ORD-001 | Orders list loads | ORD-01 |
```

The heading format is reviewed field by field. A one-row case has no fields to review, so it is
flagged `no field table`.

**A catalog Claude generates** has one file per feature and IDs `<id_prefix>-TC-NNN` (exactly three
digits). An example for the plugin's made-up ShopLite app:

```markdown
### SL-TC-004 — Orders list is newest first

| Field | Value |
|---|---|
| Feature | Orders |
| Type | rule |
| Priority | High |
| Requirements | ORD-01, UF-01 |
| Preconditions | Signed in as a test customer with more than one order |
| Test Data | - |
| Steps | 1. Open Home<br>2. Tap "Orders" in the bottom bar |
| Steps Sources | UF-01 |
| Expected Result | The Orders screen lists the customer's orders, newest first, 20 per page. [ORD-01] |
| Expected Sources | ORD-01 |
| Mutation | none |
| Status | ready |
| Notes | - |
```

| Field | What it means |
|---|---|
| Requirements | The statement IDs the case checks. |
| Expected Sources | The approved IDs the expected result comes from (part of Requirements). |
| Steps Sources | Where the steps come from. Observed content (code, device) may guide the steps, never the expected result. |
| Expected Result | An observable outcome, with its ID in `[ ]`. |
| Type | `navigation`, `rule`, `workflow`, `validation`, `content` or `error`. |
| Priority | `High`, `Medium` or `Low`. |
| Mutation | `none`, or what the case changes (`create`, `edit`, `cancel`, `delete`); you approve it before the run. |
| Status | `proposed` (no approved source yet; never executed), `blocked` (sources not READY), `ready` (every expected source READY). |

IDs are stable: a case is never renumbered and an ID is never reused.

## 10. What Claude will never do

- test production, or press Pay / enter card data;
- change data (mutations) without your approval;
- take passwords, tokens or keys in the chat, or write secrets into files, evidence or reports;
- use an expected result without an approved source;
- change code or configuration (including `.gitignore`, MCP, ARTEMIS) without your approval;
- start the QA skill on its own — you run `/artemis-flutter-qa:flutter-qa`.

## 11. Everyday commands

| Command | Where | What it does |
|---|---|---|
| `/artemis-setup:verify` | Claude Code | Check that ARTEMIS and both MCP servers work |
| `/artemis-setup:update` | Claude Code | Install the release of a newer plugin version (asks first; rolls back on failure) |
| `/artemis-setup:rollback` | Claude Code | Go back to the previous release (asks first) |
| `/artemis-setup:uninstall` | Claude Code | Remove the registrations and releases (asks first) |
| `claude plugin list` | terminal | Show the installed plugin versions |

Update the plugins (terminal), then restart Claude Code and run `/artemis-setup:update`:

```
claude plugin marketplace update artemis-platform
claude plugin update artemis-setup@artemis-platform
claude plugin update artemis-flutter-qa@artemis-platform
```

## 12. Troubleshooting

| Symptom | Fix |
|---|---|
| `claude` is not recognized | install the Claude Code CLI (`docs/INSTALL.md` section 0.1) |
| `marketplace add` fails or hangs | run the `git ls-remote` check of section 2 and sign in |
| a plugin or `/artemis-setup:…` command is missing | restart Claude Code; `claude plugin list` must show both plugins |
| `adb` is not recognized | install platform-tools and add it to `PATH` (`docs/INSTALL.md` section 0.2), restart the terminal and Claude Code |
| `adb devices` shows `unauthorized` / `offline` | section 4, step 3 |
| QA finds no API calls | the installed build does not log through PrettyDioLogger (section 5) |
| ARTEMIS "does not work" | ask Claude to "call `mobile_diagnose`" — the verdict must be `ready` or `degraded`; ignore any Gemini / LLM key finding |

Never paste keys, tokens, `.env` contents or `~/.claude.json` into a chat or a ticket.

## 13. Read more (in the artemis-platform repo)

- `docs/INSTALL.md` (Arabic: `docs/INSTALL.ar.md`) — the full installation guide
- `docs/WRITING-USER-FLOW-AND-BUSINESS-LOGIC.md` (Arabic: `.ar.md`) — writing your requirement documents
- `docs/artemis-flutter-qa/COLLEAGUE-QUICKSTART.md`, sections C–F — onboarding, execution, reports, troubleshooting, with every command Claude runs
- `docs/COLLEAGUE-ACCEPTANCE-CHECKLIST.md` — hands-on checklist

---

# الدليل بالمصري

## 1. يعني إيه ARTEMIS

- **Claude هو مخ الاختبار** (بيخطط، وبياخد القرار، وبيتأكد، وبيكتب التقرير). **ARTEMIS هو اللي ماسك
  الموبايل**: بيشوف شاشة الأندرويد وبيدوس ويعمل swipe ويكتب، من خلال اتنين MCP servers: `artemis` و
  `artemis-adb`.
- كله جاي من repo واحد و marketplace واحد في Claude Code اسمه **artemis-platform**:
  - `artemis-setup` (plugin): بينزّل نسخة ARTEMIS متثبتة (pinned)، ويسجّل الـ MCP servers الاتنين،
    ويعمل verify و update و rollback و uninstall.
  - `artemis-flutter-qa` (plugin): QA لتطبيقات Flutter على أندرويد — test cases من مستندات
    المتطلبات بتاعتك، بتتنفذ على موبايلك، بأدلة من الشاشة والـ API وتقرير QA في الآخر.
- **مش محتاج أي LLM / Gemini key.** ماتعملش واحد.

## 2. قبل ما تبدأ

| المطلوب | اتأكد بـ |
|---|---|
| Windows 10 أو 11 (macOS / Linux لسه مش مدعومين) | — |
| Claude Code **CLI** — لازم، حتى لو بتستخدم Claude Desktop | `claude --version` |
| Git for Windows، ومعاك صلاحية قراءة على الـ repo بتاع artemis-platform في Azure DevOps | `git --version` |
| uv | `uv --version` |
| Python **متثبت على الجهاز** 3.13 أو 3.12 — الـ setup دايمًا بيستخدمه، مش الـ Python بتاع uv (لأن Smart App Control بيمنعه) | `python --version` |
| Android platform-tools (`adb`) على الـ `PATH`، عشان التيست على الموبايل | `adb version` |

اعمل sign in على Azure DevOps مرة واحدة من الـ terminal (Claude Code مايعرفش يرد على شاشة الـ sign in).
لازم يطبع سطر فيه `refs/heads/main`:

```
git ls-remote https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform
```

**تكتب فين إيه:** أي أمر بيبدأ بـ `claude` أو `git` أو `uv` أو `python` أو `adb` بيتكتب في
**الـ terminal** (PowerShell أو Command Prompt). وأي أمر بيبدأ بـ `/` بيتكتب **جوه Claude Code**.

## 3. التثبيت والتأكد (حوالي 10 دقايق)

في الـ terminal:

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform
claude plugin install artemis-setup@artemis-platform
claude plugin install artemis-flutter-qa@artemis-platform
```

اقفل Claude Code وافتحه تاني. بعدين جوه Claude Code:

```
/artemis-setup:check
/artemis-setup:setup
```

`check` مابيغيرش أي حاجة. `setup` هيوريك الخطة الأول، وبعدين ينزّل نسخة ARTEMIS المتثبتة في
`%LOCALAPPDATA%\artemis-setup` ويسجّل `artemis` و `artemis-adb`. لو عندك تسجيل قديم بنفس الأسامي
مش الـ plugin اللي عامله، Claude هيسألك الأول قبل ما يغيّره.

اقفل Claude Code وافتحه تاني، وبعدين:

```
/artemis-setup:verify
```

كل سطر لازم يقول PASS. وفي الـ terminal، `claude mcp list` لازم يبيّن `artemis` و `artemis-adb`
متوصلين (connected).

## 4. وصّل الموبايل

1. على **موبايلك إنت**: Settings ← About phone ← دوس على **Build number** سبع مرات، وبعدين من
   Developer options شغّل **USB debugging**.
2. وصّله بالـ USB (أو شغّل emulator) ووافق على **"Allow USB debugging?"** اللي هتطلع على الموبايل.
3. في الـ terminal، `adb devices` لازم يطلّع الموبايل وحالته `device`:
   - `unauthorized` ← افتح قفل الموبايل ووافق على الرسالة (لو ماظهرتش، شيل الكابل ورجّعه)؛
   - `offline` أو مش ظاهر خالص ← شيل الكابل ورجّعه، جرّب كابل data أو USB port تاني.
4. **افتح قفل الموبايل بنفسك** — ARTEMIS عمره ما بيصحّي الموبايل أو يفتح قفله.
5. في Claude Code اكتب: "call artemis-adb list_devices". موبايلك لازم يظهر وحالته `device`.

## 5. أول QA run على مشروع Flutter بتاعك

**الأول، الـ build لازم يسجّل الـ HTTP.** نزّل على الموبايل نسخة debug / test بتسجّل كل HTTP call
عن طريق **PrettyDioLogger** (الـ package اسمها `pretty_dio_logger`) في الـ logcat، ومعاها الـ headers والـ bodies بتاعة الـ requests. الـ QA plugin
بيقرا اللوج ده عشان أدلة الـ API، وعشان يعرف الـ build بيكلم أنهي backend environment، فلو
الـ build بيكلم production بيتوقف. اتأكد: افتح شاشة بتكلم الـ backend، وبعدين في الـ terminal:

```
adb logcat -d -s flutter | findstr /C:"Request" /C:"Response"
```

لازم تشوف سطور `Request` / `Response` بتاعة PrettyDioLogger. اللوج ممكن يكون فيه tokens: أوعى
تحطه في chat أو ticket.

بعد كده افتح Claude Code **في الـ root بتاع مشروع الـ Flutter** (لازم يكون git repository) وشغّل:

```
/artemis-flutter-qa:flutter-qa
```

أول مرة، Claude بيجهّز المشروع (onboarding) مرة واحدة:

1. discovery للقراية بس (التطبيقات، والـ hosts، والمستندات، وملفات `.env` بأسامي المفاتيح بس)؛
2. ملف إعداد للمشروع `.qa/project.toml` **إنت اللي بتأكده** — وأهم حاجة فيه: أنهي backend hosts
   بيئات test وأنهي production؛
3. فولدر الـ runs (زي `qa/`) لازم يبقى في الـ git-ignore؛ Claude هيسألك قبل ما يعدّل `.gitignore`؛
4. مستندات الـ User Flow / Business Logic والـ test-case catalog بتوعك، بعد ما تتفهرس، والمتطلبات
   تكون إنت معتمدها (القسم 8).

وبعد كده في كل run: إنت بتوافق على الـ scope وعلى أي تغيير في الداتا، وClaude بيعدّي الـ device
gate، وبينفّذ بأدلة من الشاشة والـ API، وبيكتب تقرير الـ QA.

## 6. هتاخد إيه بعد الـ run

كل حاجة من الـ run الواحد بتبقى في فولدر واحد، `qa/run-YYYY-MM-DD-<env>` (`qa` ده الافتراضي في القالب؛ والفولدر بتاعك هو `[runs] dir` في الـ profile). Claude بيبني كل التقارير بالـ scripts بتاعة البلاجن من `results.json` والأدلة. أوعى
تعدّل تقرير بإيدك: الداتا هي اللي بتتصلّح والتقرير بيتعمل من جديد.

```
qa/run-YYYY-MM-DD-<env>/
├── <name_prefix>_Final_QA_Report_<ENV>_<date>.html
├── <name_prefix>_Final_QA_Report_<ENV>_<date>.html.check.json
├── results.json
├── run_env.json
├── device_state.json
├── scope.md
├── report/
│   ├── summary.html
│   ├── <suite>.html
│   └── validation.json
├── evidence/
│   ├── ENV-CHECK/
│   └── <TC-ID>/
│       ├── *.png / *.jpg
│       ├── api.json
│       └── api.log
├── Postman/
│   ├── <ENV>_Failed_Requests.postman_collection.json
│   └── README.md
└── perf/
    ├── perf.json
    └── perf-report.html
```

### تقرير الـ QA — ليك وللتيم وللمدير بتاعك

| الملف | فايدته إيه |
|---|---|
| `<name_prefix>_Final_QA_Report_<ENV>_<date>.html` | **ده الملف اللي بتبعته.** ملف واحد كامل: بيفتح في أي حتة والـ screenshots جواه. أول حاجة فيه الـ cycle blockers، بعدين الأرقام لكل suite والـ coverage ونسبة النجاح، وبعدين كل FAIL ومعاه الـ defect والمسؤول (owner) والخطورة (severity)، والـ expected result منقول من المتطلب المعتمد، والنتيجة الفعلية، والأدلة. |
| `….html.check.json` | الفحوصات اللي اتعملت على التقرير ده، كل واحدة OK أو FAIL ومعاها السبب. لو فحص فشل، بناء التقرير بيخلص بـ error. |
| `report/summary.html` و `report/<suite>.html` | التقرير بالتفصيل: صفحة ملخص وصفحة لكل suite. |
| `report/validation.json` | نتيجة التحقق من التقرير: الـ errors لازم تبقى 0؛ والـ warnings بتقول على حقول في الـ run ماتملتش. |

### الأدلة — ليه كل test case نجح أو فشل

| الملف | فايدته إيه |
|---|---|
| `evidence/<TC-ID>/*.png / *.jpg` | الشاشات اللي اتبنى عليها الحكم على الـ test case ده. |
| `evidence/<TC-ID>/api.json` و `api.log` | الـ API calls اللي حصلت أثناء الـ test case: الـ method والـ URL والـ status والوقت بالـ ms والـ headers المحفوظة والـ bodies. متشال منها الأسرار: قيم Authorization / bearer والـ JWTs وحقول password / otp / token. |
| `evidence/ENV-CHECK/` | الـ calls اللي في أول الـ run وبتبيّن الـ build بيكلم أنهي backend environment. |

### داتا الـ run

| الملف | فايدته إيه |
|---|---|
| `results.json` | المصدر الوحيد لكل التقارير: الـ environment والـ build والـ test cases والـ defects. |
| `run_env.json` | الـ environment والـ hosts اللي اتعرفوا. |
| `device_state.json` | الموبايل اللي اتأكدنا منه للـ run. |
| `scope.md` | الـ scope وتغييرات الداتا (mutations) اللي إنت وافقت عليها. |

### Postman — لفريق الـ Backend

| الملف | فايدته إيه |
|---|---|
| `Postman/<ENV>_Failed_Requests.postman_collection.json` | الـ calls اللي فريق الـ Backend محتاج يبص عليها: كل call رجّع HTTP error أو مارجّعش رد، وكل call ورا test case حالته FAIL أو BLOCKED أو NEEDS MORE EVIDENCE والمسؤول عنه Backend أو Shared أو لسه مااتحددش — ومنها ردود HTTP 200 فيها داتا business غلط. كل request معاه الـ method والـ path والـ headers والـ body زي ما اتسجلوا، والرد اللي رجع، وأرقام الـ test cases، والمتوقع مقابل الفعلي، والـ defect. |
| `Postman/README.md` | إزاي تراجعه: لستة الـ requests، والـ Backend defects اللي بيغطيها، واللي اتساب برّه وليه، وقواعد الأمان. |

**للقراية، مش للتشغيل.** ماتستخدمش الـ Collection Runner ولا الـ monitors. الـ requests المتعلّم عليها
**DO NOT SEND** غيّرت داتا أثناء الـ run. الـ Authorization header موجود بس متعطّل
(`Bearer {{accessToken}}`)؛ حط الـ test token بتاعك على جهازك بس، وأوعى توجّهه على production.
Claude عمره ما بيبعت الـ collection، وبيرفض يعملها لو الـ host بتاع production أو مش معروف. ولو الـ run
مافيهوش calls فشلت، الـ collection بتطلع فاضية (`0 requests, 0 folders`).

### الـ Performance — بس لو طلبته

اطلب من Claude تقرير الـ performance بتاع الـ run؛ واسم اللي وافق عليه بيتكتب في التقرير.

| الملف | فايدته إيه |
|---|---|
| `perf/perf-report.html` | كل API call متصنّف FAST (≤ 2000 ms) أو MEDIUM (≤ 5000 ms) أو SLOW (> 5000 ms) أو NOT MEASURED، ولكل endpoint أقل / متوسط (median) / أكبر وقت. |
| `perf/perf.json` | نفس النتايج كداتا. |

وقت تحميل الشاشات والتنقل مابيتقاسش. الـ call الـ SLOW بيتسجّل كملاحظة مش FAIL: عمره ما بيغيّر نتيجة QA،
ولا بيظهر في تقرير الـ QA، ولا بيعمل أي API call أو أمر على الموبايل زيادة.

وقبل أي run كمان بتلاقي `.qa/readiness/readiness-report.md`: أنهي test cases بقت READY، وإيه اللي
موقّف الباقي، وسؤال واحد لكل حاجة موقّفة.

## 7. تقرا النتايج إزاي: الحالة، والمسؤول، والخطورة

### حالة كل test case

| الحالة | معناها |
|---|---|
| PASS | مطابق للـ expected result المنقول من المتطلب؛ واتشيّك على الشاشة والـ API الاتنين. |
| FAIL | عكس المتطلب المعتمد، ومعاه دليل من الشاشة + الـ API أو الكود. |
| BLOCKED | ماقدرش يوصل للخطوة أو يكمّلها (فشل قبلها، أو مشكلة في الـ environment، أو متطلب مش جاهز). |
| NEEDS MORE EVIDENCE | فيه حاجة شكلها غلط، بس الأدلة مش كفاية تثبت مين السبب أو إيه هي. |
| NOT TESTED | الحالة اللي الـ test case محتاجها ماكانتش موجودة وقت الـ run. |
| NOT APPLICABLE | خطوة شرطية التطبيق ماعرضهاش. |
| NOT RUN | جوه الـ scope بس ماتنفذش (مثلًا مستني موافقة). |

نسبة النجاح = PASS ÷ (PASS + FAIL). الـ coverage = (PASS + FAIL) ÷ الـ test cases اللي جوه الـ scope.
و BLOCKED و NOT TESTED و NOT RUN و NEEDS MORE EVIDENCE دايمًا بيظهروا لوحدهم.

### Backend ولا Flutter؟ مين المسؤول عن المشكلة

في كل FAIL، Claude بيحدد مين لازم يصلّح **بعد** ما يقرا أدلة الـ API بتاعة الخطوة اللي فشلت
(`evidence/<TC-ID>/api.json`) — الـ request اللي تبع الخطوة دي بالظبط، مش أي request حصل جنب الشاشة.
والتقرير بيكتب الدليل اللي اتبنى عليه القرار: `METHOD path -> status` والحقل اللي في الرد.

| الأدلة بتقول إيه | المسؤول |
|---|---|
| الـ request المتوقع ماتبعتش خالص | Flutter |
| الـ request راح لـ endpoint أو method غلط، أو بـ parameters غلط أو ناقصة | Flutter |
| request صح، والرد 5xx | Backend |
| request صح، والرد 4xx والمتطلب بيقول العملية المفروض تنجح | Backend |
| request صح، والرد 2xx بس الداتا مخالفة للمتطلب (حقل مطلوب `null` / فاضي، status غلط، سعر غلط، عنصر ناقص) | Backend |
| رد 2xx فيه قيمة مش مترجمة مع إن الـ language header صح | Backend |
| الـ server-driven step / flow engine مارجّعش الخطوة الجاية المكتوبة في المتطلبات | Backend |
| رد 2xx صح وداتا صح، بس الشاشة عارضة حاجة تانية (داتا قديمة، حقل غلط أو ناقص) | Flutter |
| الـ error راجع صح، بس الشاشة مابتعرضش رسالة أو بتعرض رسالة غلط، أو شاشة فاضية، أو translation key زي ما هو | Flutter |
| التطبيق بيقرا حقل في قرار معتمد بيقول مايتستخدمش | Flutter |
| Flutter exception في اللوج بعد رد سليم | Flutter |
| الـ request عمل timeout أو أخد أكتر من 5000 ms | Backend (performance)، إلا لو الـ timeout في التطبيق أقصر من المسموح |
| لينك الصورة في الرد سليم، بس الشاشة عارضة الصورة البديلة (fallback) أو مفيش حاجة | Flutter |
| لينك الصورة `null` أو فاضي أو مكتوب غلط | Backend |
| عقد الـ API واستخدام التطبيق ليه مختلفين، والاتنين معاهم حق في جزء | Shared — وبيتكتب جزء كل طرف |
| المتطلب ناقص، أو مش كامل، أو مصدرين متعارضين | Product |
| الموبايل offline، أو التطبيق مش متثبت، أو الحساب مش شغال، أو الـ ADB فصل، أو داتا الاختبار ناقصة | Environment — مش bug في المنتج |

- عمره ما بيقول Flutter علشان الشاشة عارضة error وبس: بيشيّك على الـ endpoint الأول.
- عمره ما بيقول Backend علشان المستخدم شايف نتيجة غلط وبس: بيشيّك على الرد الأول.
- الداتا الناقصة في environment الاختبار عمرها ما بتبقى bug في Flutter.
- لو السبب الأصلي في الـ Backend والتطبيق كمان بيتعامل معاه غلط ← **نتيجتين**: واحدة Backend (السبب
  الأصلي) وواحدة Flutter (طريقة التعامل)، ومربوطين ببعض.
- الـ FAIL عمره ما بيبقى المسؤول عنه Unknown: لو الأدلة مش كفاية تثبت مين، النتيجة بتبقى NEEDS MORE
  EVIDENCE.

### الخطورة (Severity)

| الخطورة | معناها |
|---|---|
| Critical | بتوقّف flow أساسي (زي login، أو الحجز، أو عمل عقد، أو الدفع، أو الزيارات) أو بتضيّع داتا. |
| Major | متطلب باظ، بس فيه طريقة تانية تعدّي بيها. |
| Minor | كلام، أو شكل، أو حاجة مش بتوقّف حاجة. |

الـ **cycle blocker** هو FAIL أو BLOCKED متأكد منه وبيمنع إن الـ scenario يكمل أو يتقبل؛ والتقرير النهائي
بيبدأ بيهم.

### كل FAIL في التقرير بيبقى فيه

- خطوات إعادة المشكلة، من أول شاشة؛
- الـ expected result منقول من المتطلب المعتمد، والنتيجة الفعلية زي ما ظهرت على الشاشة؛
- screenshot للحالة الغلط، متاخدة لحظة الفشل؛
- سطر الـ API ومعاه جزء من الرد (لمشاكل الداتا أو السيرفر)، أو مكان الكود `file:line` والكود ده بيعمل
  إيه (لمشاكل التطبيق)؛
- المسؤول والخطورة؛
- أرقام المتطلبات والقرارات.

### مثال: شكل الـ FAIL في التقرير النهائي

ده output حقيقي من البلاجين، مش رسمة: الـ test بتاع التقرير جوه البلاجين نفسه بيطلّعه من داتا
وهمية (app اسمه **Example** على `example.net`، واتنين test case). فيه أجزاء من التقرير متشالة مكان
الـ `⋯`، والـ screenshot مكانها placeholder. الـ labels بتاعة التقرير فضلت إنجليزي، زي ما التقرير
بيطبعها بالظبط.

```text
Example — Final QA report — UAT — 2026-01-02
⋯ run details: app, build, device, environment, account, run window ⋯
Report check PASSED: 2 screenshots (each once), 2 API calls in full (+0 listed by URL),0 logs; results validation 0 errors.

Summary — UAT run
1 Pass | 1 Fail | 0 Blocked | 0 Needs More Evidence | 0 Not Tested | 0 Not Applicable | 0 Not Run
Execution coverage   100%   (PASS + FAIL) ÷ in scope
Pass rate            50%    PASS ÷ (PASS + FAIL)
No confirmed cycle blockers.

Test case | Scenario        | Result | Issue category | Defect
TC-01     | Login works     | PASS   | —              |
TC-02     | Item list loads | FAIL   | Backend issue  | DEF-1

⋯ Test cases → Items ⋯
TC-02 — Item list loads                               [FAIL] [Backend] [Major]
Rule / decision: BL-2 · Issue category: Backend issue
  • DEF-1 — Item list result is null · Backend · Major
Preconditions
  Logged in.
Steps
  1. Open Items
Expected (from the rule)
  Items are listed.
Actual
  Empty screen; result is null.
Reason
  GET /api/v1/Items -> 200 with result null (row 5).
Screenshots
  [screenshot embedded here]  TC-02 — Empty item list.  TC-02/screen.png
API evidence
  GET /api/v1/Items → 200
  GET https://uat-api.example.net:8001/api/v1/Items  200  900 ms · TC-02/api.json #1
  Headers: Accept-Language: ar
  Response body
  { "success": true, "result": null }
Evidence files
  qa/run-2026-01-02-uat/evidence/TC-02/screen.png
  qa/run-2026-01-02-uat/evidence/TC-02/api.log
```

تقراه إزاي:

- **المربعات والنسبتين** دول ملخص الـ run: الـ pass rate = PASS ÷ (PASS + FAIL)، والـ coverage =
  (PASS + FAIL) ÷ اللي في الـ scope.
- **FAIL · Backend · Major** دي الحالة والمسؤول والخطورة. Backend، عشان الـ request كان صح والـ
  response كان 2xx بس فيه field مطلوب قيمته `null` (جدول المسؤولية اللي فوق).
- **Rule / decision: BL-2** ده الـ requirement المعتمد اللي الـ expected result متاخد منه بالنص.
  الـ test case عمره ما بيألّف الـ expected result.
- **Reason** بيكتب دليل الـ API اللي حسم المسؤولية بالشكل ده `METHOD path -> status` ومعاه الـ field
  الغلط.
- **API evidence** بيوريك الـ call اللي اتسجل: الـ URL كامل، الـ status، الوقت، الـ headers والـ
  response body، والـ secrets متشالة.
- **Evidence files** دي المسارات جوه فولدر الـ run، عشان أي حد يفتح الـ screenshot والـ log الأصليين.
- وعشان المسؤول Backend، نفس الـ call بيدخل كمان في الـ Postman collection بتاعة الـ run، عشان فريق
  الـ Backend يقراه (مش يشغّله).

## 8. مستندات الـ User Flow والـ Business Logic بتاعتك

> أي expected result بييجي بس من statements حد اعتمدها — عمره ما بييجي من اللي التطبيق بيعمله دلوقتي.

### الجملة دي معناها إيه

كل test case بيقارن بين حاجتين:

- **Actual** — اللي حصل فعلاً على الشاشة وفي الـ API.
- **Expected** — اللي **المفروض** يحصل.

البلاجين مُصرّ إن الـ Expected ييجي من **مستند مكتوب حد اعتمده**. مش من الكود، ومش إن Claude
يتفرج على التطبيق ويكتب اللي شافه.

### ليه؟ مثال بسيط

افترض إن التطبيق فيه bug، وشاشة الطلبات بتعرض **الأقدم** الأول.

| الـ Expected جه منين | النتيجة |
|---|---|
| Claude اتفرج على التطبيق وكتب «الطلبات بتتعرض الأقدم الأول» | الـ test هيبقى **PASS** — والـ bug هيعدّي كأنه صح ✗ |
| المستند المعتمد بيقول `ORD-01`: الطلبات بتتعرض الأحدث الأول | الـ test هيبقى **FAIL** — والـ bug هيتمسك ✓ |

لو أخدنا الـ Expected من التطبيق نفسه، كل الـ tests هتعدّي دايماً، والـ QA ملوش لازمة.

### المستندات اللي البلاجين بيقراها

| المستند | بيقول إيه | مثال |
|---|---|---|
| **Business Logic** | **إيه اللي لازم يكون صح**: القواعد، الـ validations، الحسابات، الصلاحيات، الحالات، الرسايل | «الطلب اللي حالته New ينفع يتلغي، والتطبيق يطلب تأكيد الأول.» |
| **User Flow** | **المستخدم بيروح فين وإزاي**: ترتيب الشاشات، الزراير، الـ Back | «Home ← تدوس Orders ← قايمة الطلبات» |
| Decisions (اختياري) | قرار جه بعدين وبيغيّر statement قديم | «`DEC-01` بيغيّر `ORD-02`» |
| الكود / التطبيق دلوقتي | الـ implementation الحالي بس | **عمره ما بيبقى Expected** |

### يعني إيه statement؟

الـ statement قاعدة واحدة ليها ID ثابت:

```
- **ORD-01** The Orders screen lists the customer's orders, newest first, 20 per page.
- **ORD-04** A cancellation fee applies after 24 hours. The fee amount is TBD.
```

القواعد اللي البلاجين بيتأكد منها:

- **ملفات Markdown (`.md`) بس.** Word و PDF وصفحات الـ wiki مابتتقريش.
- **الـ ID أول حاجة في السطر.** `- **ORD-01** …` و `## UF-01 Open orders` و `| ORD-01 | … |` كده
  تعريف؛ أما `- Rule ORD-01: …` فده مجرد إشارة للـ ID.
- **قاعدة واحدة في كل block** — عنوان مع الكلام اللي تحته، أو صف في جدول، أو بند في list. الـ block
  كله هو اللي بيتعمد.
- **كل ID يتعرّف مرة واحدة.** لو اتعرّف في ملفين مختلفين يبقى CONFLICTING.
- **ممنوع `TBD` / `TODO` / `to be confirmed`.** الـ statement اللي فيها كلمة منهم بتبقى PARTIAL،
  حتى لو معتمدة. عشان كده `ORD-04` اللي فوق مينفعش يطلع منه Expected.

### يعني إيه «حد اعتمدها»؟

- اللي ليه صلاحية يعتمد المتطلبات (زي الـ product owner) بيعتمد **كل ID لوحده**، مثلاً «ORD-01
  approved».
- Claude بيكتب سطر لكل ID في `.qa/approvals.md`، ومعاه **hash** لنص الـ statement.
- «كله approved» أو «من ORD-01 لـ ORD-10» **مش مقبولين**.
- لو مكتوب جوه المستند «Status: approved» فده **مش** اعتماد بالنسبة للبلاجين.
- لو حد **عدّل** نص الـ statement بعد الاعتماد، الـ hash بيتغيّر، والاعتماد بيبقى قديم ولازم يتعمل
  تاني.

### قبل الـ run: بوابة الجاهزية (readiness gate)

قبل ما Claude يلمس الموبايل، البلاجين بيدّي كل statement حالة:

| الحالة | معناها |
|---|---|
| **READY** | معتمدة، ونصها ماتغيّرش، ومفيهاش TBD، ومفيش تعارض |
| PARTIAL | فيها TBD أو حاجة شبهها |
| MISSING | فيه test case بيشاور على ID مش متعرّف في أي مستند متسجّل |
| CONFLICTING | الـ ID متعرّف في ملفين |
| OUTDATED / UNKNOWN APPROVAL | مش معتمدة، أو اتعدّلت بعد الاعتماد |

**أي test case بيشاور على statement مش READY بيبقى BLOCKED ومش بيتشغّل.** ولو فيه قرار زي `DEC-01`
بيغيّر `ORD-02`، يبقى أي test على `ORD-02` محتاج `DEC-01` كمان يبقى READY.

Claude بيوريك الناقص على شكل سؤال. ده مشروع المثال بتاع البلاجين قبل أي اعتماد:

```
test cases 3: READY 0, BLOCKED 3; requirements READY 0, PARTIAL 0, MISSING 0, CONFLICTING 0, OUTDATED/UNKNOWN APPROVAL 4; NOT APPLICABLE 0
Q (needed by 1, alone unblocks 1): Approve ORD-01 (bl, docs/business-logic.md:7, hash bc36c7d26245) as a requirement? (no approval record)
```

### ده بيبان في التقرير إزاي

في مثال التقرير اللي في القسم 7:

- **Expected (from the rule)** منقول بالحرف من الـ statement المعتمد.
- **Rule / decision: BL-2** ده الـ ID اللي الـ Expected جه منه.

يعني أي FAIL تقدر ترجع بيه لسطر واحد في مستند حد اعتمده، ومحدش يقدر يقول «مين قال إن ده المفروض
يحصل؟».

### مالكش مستندات لسه؟

- Claude يقدر يكتب مسودة الـ statements لـ **feature واحدة في المرة**، من الكود والتطبيق ومن الـ API
  calls.
- كل سطر في المسودة عليه علامة بتقول جه منين (مثلاً OBSERVED من الكود)، أو بيبقى سؤال للـ Product.
- المسودة **مش requirement** لحد ما حد يعتمدها ID بـ ID. يعني الفكرة لسه ماشية: اللي اتاخد من
  التطبيق محتاج إنسان يقول «أيوه، ده الصح» الأول.
- المستند اللي مكتوب من الكود بيتسجّل بـ `status_hint = "observed"` في `.qa/project.toml`. ده بيساعد
  في **خطوات** الـ test بس، وعمره ما بيدّي Expected.

### الخلاصة ليك

1. اكتب الـ Business Logic والـ User Flow بـ **Markdown**، وكل قاعدة ليها **ID أول حاجة في السطر**.
2. شيل أي **TBD** من القواعد اللي عايزها تتختبر.
3. سجّل الملفات في `.qa/project.toml` ومعاها الـ `id_patterns` بتاعتها.
4. خلّي الـ product owner يعتمد **كل ID لوحده**.
5. لو عدّلت مستند، **اعتمده تاني**.

الدليل كامل بالأمثلة: `docs/WRITING-USER-FLOW-AND-BUSINESS-LOGIC.md` (بالعربي:
`docs/WRITING-USER-FLOW-AND-BUSINESS-LOGIC.ar.md`) في الـ repo بتاع artemis-platform.

## 9. شكل الـ test case

كل test case بيختبر statements معتمدة وبيذكر أرقامها. والـ test case اللي مابيذكرش أي ID لمتطلب بيبقى
BLOCKED. ورقم الـ test case بيفضل هو هو في كل حتة: فولدر الأدلة، والنتايج، والتقرير.

**الـ catalog الموجود عندك** بيتسجّل للقراية بس؛ Claude عمره ما بيعدّله أو يغيّر أرقامه. فيه شكلين
ينفعوا — عنوان وتحته جدول حقول، أو صف واحد في جدول لكل case:

```markdown
### TC-ORD-001 — Orders list loads

| Field | Value |
|---|---|
| Requirements | ORD-01 |
| Steps | 1. Open Orders |
| Expected | Orders are listed newest first. [ORD-01] |
```

```markdown
| ID | Title | Refs |
|---|---|---|
| TC-ORD-001 | Orders list loads | ORD-01 |
```

الشكل اللي بعنوان بيتراجع حقل حقل. والـ case اللي في صف واحد مالوش حقول تتراجع، فبيتعلّم عليه
`no field table`.

**الـ catalog اللي Claude بيعمله** فيه ملف لكل feature، والأرقام بشكل `<id_prefix>-TC-NNN` (تلات أرقام
بالظبط). مثال من تطبيق ShopLite الوهمي اللي جوه البلاجن:

```markdown
### SL-TC-004 — Orders list is newest first

| Field | Value |
|---|---|
| Feature | Orders |
| Type | rule |
| Priority | High |
| Requirements | ORD-01, UF-01 |
| Preconditions | Signed in as a test customer with more than one order |
| Test Data | - |
| Steps | 1. Open Home<br>2. Tap "Orders" in the bottom bar |
| Steps Sources | UF-01 |
| Expected Result | The Orders screen lists the customer's orders, newest first, 20 per page. [ORD-01] |
| Expected Sources | ORD-01 |
| Mutation | none |
| Status | ready |
| Notes | - |
```

| الحقل | معناه |
|---|---|
| Requirements | أرقام الـ statements اللي الـ case بيختبرها. |
| Expected Sources | الأرقام المعتمدة اللي الـ expected result جاي منها (جزء من الـ Requirements). |
| Steps Sources | الخطوات جاية منين. الحاجات اللي اتشافت من الكود أو الموبايل ممكن توجّه الخطوات، بس عمرها ما بتبقى expected result. |
| Expected Result | نتيجة تتشاف، وجنبها رقمها بين `[ ]`. |
| Type | `navigation` أو `rule` أو `workflow` أو `validation` أو `content` أو `error`. |
| Priority | `High` أو `Medium` أو `Low`. |
| Mutation | `none`، أو الـ case بيغيّر إيه (`create` أو `edit` أو `cancel` أو `delete`)؛ وإنت بتوافق عليه قبل الـ run. |
| Status | `proposed` (لسه مالوش مصدر معتمد؛ ومابيتنفذش)، `blocked` (المصادر مش READY)، `ready` (كل مصادر الـ expected بقت READY). |

الأرقام ثابتة: الـ case عمره ما بيتغيّر رقمه، والرقم عمره ما بيتستخدم تاني.

## 10. حاجات Claude عمره ما هيعملها

- يختبر على production، أو يدوس Pay / يدخّل بيانات كارت؛
- يغيّر داتا (mutations) من غير موافقتك؛
- ياخد passwords أو tokens أو keys في الـ chat، أو يكتب أسرار في ملفات أو أدلة أو تقارير؛
- يستخدم expected result من غير مصدر معتمد؛
- يغيّر كود أو إعدادات (منها `.gitignore` و MCP و ARTEMIS) من غير موافقتك؛
- يشغّل الـ QA skill من نفسه — إنت اللي بتشغّل `/artemis-flutter-qa:flutter-qa`.

## 11. الأوامر اللي هتستخدمها كل يوم

| الأمر | فين | بيعمل إيه |
|---|---|---|
| `/artemis-setup:verify` | Claude Code | يتأكد إن ARTEMIS والـ MCP servers الاتنين شغالين |
| `/artemis-setup:update` | Claude Code | ينزّل النسخة بتاعة plugin أحدث (بيسأل الأول؛ ولو فشل بيرجع لوحده) |
| `/artemis-setup:rollback` | Claude Code | يرجع للنسخة اللي قبلها (بيسأل الأول) |
| `/artemis-setup:uninstall` | Claude Code | يشيل التسجيلات والنسخ (بيسأل الأول) |
| `claude plugin list` | terminal | يعرض نسخ الـ plugins المتثبتة |

عشان تعمل update للـ plugins (في الـ terminal)، وبعدين اقفل Claude Code وافتحه وشغّل `/artemis-setup:update`:

```
claude plugin marketplace update artemis-platform
claude plugin update artemis-setup@artemis-platform
claude plugin update artemis-flutter-qa@artemis-platform
```

## 12. لو حاجة مش شغالة

| المشكلة | الحل |
|---|---|
| `claude` مش معروف كأمر | نزّل Claude Code CLI (`docs/INSTALL.md` القسم 0.1) |
| `marketplace add` بيفشل أو بيعلّق | شغّل أمر `git ls-remote` اللي في القسم 2 واعمل sign in |
| plugin أو أمر `/artemis-setup:…` مش ظاهر | اقفل Claude Code وافتحه؛ `claude plugin list` لازم يبيّن الـ plugins الاتنين |
| `adb` مش معروف كأمر | نزّل platform-tools وحطه على الـ `PATH` (`docs/INSTALL.md` القسم 0.2)، واقفل الـ terminal و Claude Code وافتحهم |
| `adb devices` بيقول `unauthorized` / `offline` | القسم 4، الخطوة 3 |
| الـ QA مش لاقي أي API calls | الـ build المتثبت مش بيسجّل عن طريق PrettyDioLogger (القسم 5) |
| ARTEMIS "مش شغال" | قول لـ Claude "call `mobile_diagnose`" — النتيجة (verdict) لازم تبقى `ready` أو `degraded`؛ وتجاهل أي حاجة عن Gemini / LLM key |

أوعى تحط keys أو tokens أو محتوى `.env` أو `~/.claude.json` في chat أو ticket.

## 13. تقرا أكتر (في الـ repo بتاع artemis-platform)

- `docs/INSTALL.md` (بالعربي: `docs/INSTALL.ar.md`) — دليل التثبيت كامل
- `docs/WRITING-USER-FLOW-AND-BUSINESS-LOGIC.md` (بالعربي: `.ar.md`) — إزاي تكتب مستندات المتطلبات
- `docs/artemis-flutter-qa/COLLEAGUE-QUICKSTART.md`، الأقسام C–F — الـ onboarding والتنفيذ والتقارير وحل المشاكل، بكل الأوامر اللي Claude بيشغّلها
- `docs/COLLEAGUE-ACCEPTANCE-CHECKLIST.md` — checklist عملي
