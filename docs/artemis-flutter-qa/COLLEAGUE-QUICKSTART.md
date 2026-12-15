> **Partly superseded (2026-12-13):** this document comes from the former standalone
> `artemis-flutter-qa` repository (deleted; now part of artemis-platform). **Sections A and B
> (prerequisites, installation, MCP registration) are replaced by `docs/INSTALL.md`** at the repository
> root: install both plugins from the `artemis-platform` marketplace and let `/artemis-setup:setup`
> install and register ARTEMIS. **Sections C to F (project onboarding, test execution, reports,
> troubleshooting) remain the usage guide.** Where it shows `artemis-flutter-qa@artemis-flutter-qa` or a
> cache path `…/cache/artemis-flutter-qa/artemis-flutter-qa/…`, read `artemis-flutter-qa@artemis-platform`
> and `…/cache/artemis-platform/artemis-flutter-qa/…`. The original text follows unchanged, except
> the `<skill>` row of the conventions table, which now points to `docs/INSTALL.md` section 1 instead
> of the superseded section B.2, and the hands-on checklist line, which now points to
> `docs/COLLEAGUE-ACCEPTANCE-CHECKLIST.md` instead of the superseded `COLLEAGUE-TRIAL.md`.

# ARTEMIS Flutter QA — Colleague Quickstart

This guide explains how to install the **ARTEMIS Flutter QA** plugin (`artemis-flutter-qa`, version
1.0.0), prepare **your own** Flutter project for its `flutter-qa` skill, run a QA cycle on an Android
device and read the outputs. It documents the plugin exactly as released (Core rules version 1).
Every command below exists in the plugin; nothing here changes how the skill works.

- What the skill is: a Claude Code skill shipped in a plugin. **Claude is the test brain** (plans, decides, validates,
  reports). **ARTEMIS is only the device layer** (screenshots, UI hierarchy, taps, swipes, text input),
  used through its MCP servers. No LLM key is used anywhere.
- What it is not: an autonomous test runner. You talk to Claude; Claude runs the scripts and the
  device tools and asks you before every decision that is yours (hosts, environment, scope,
  mutations, approvals).
- Hands-on checklist: [`docs/COLLEAGUE-ACCEPTANCE-CHECKLIST.md`](../COLLEAGUE-ACCEPTANCE-CHECKLIST.md)
  at the repository root.

Conventions in this guide:

| Placeholder | Meaning |
|---|---|
| `<skill>` | the installed plugin folder: `installPath` from `claude plugin list --json` (inside Claude Code: `${CLAUDE_PLUGIN_ROOT}`) — the plugin is installed with `docs/INSTALL.md` section 1 at the repository root |
| `<package>` | your project package: `.qa` (one app) or `.qa/<app>` (several apps in one repo) |
| `<runs.dir>` | the run-data folder named in your profile (`[runs] dir`, the template uses `qa`) |
| `<QA_DIR>` | one run folder: `<runs.dir>/run-YYYY-MM-DD-<env>`, printed by `init_run.py create` |
| `[--app <app>]` | add `--app <app>` only when your repo has several `.qa/<app>/` folders |

All scripts run **from your project root** as:

```
python -I -B -X utf8 <skill>/scripts/<script>.py ...
```

(`-I` isolated mode, `-B` no `__pycache__`, `-X utf8` UTF-8 I/O. On macOS / Linux use `python3` if
`python` is not Python 3. The plugin was built and self-tested on Windows 11 only.)

---

## A. Prerequisites

| Dependency | Version | Why | How to verify |
|---|---|---|---|
| Python | **3.11 or newer**, standard library only (no `pip install`) | every script (`tomllib` needs 3.11) | `python --version` → `Python 3.11.x` or higher |
| Git | any recent | the run folder must be proven git-ignored (`git check-ignore`); your project must be a git work tree | `git --version`; in the project: `git rev-parse --is-inside-work-tree` → `true` |
| Android SDK platform-tools (`adb`) | any recent, **on PATH** | read-only device listing, `logcat` capture, `dumpsys package` | `adb version`; `adb devices -l` lists your device as `device` |
| Android device or emulator | authorized (state `device`) | execution | `adb devices -l` |
| Claude Code | a version with plugin marketplaces (`claude plugin --help` works) | runs the plugin | `claude --version` |
| ARTEMIS (team build) with its own virtual environment | the build that provides the `artemis` and `artemis-adb` MCP servers | device observation and actions | section B.4 |
| Your app build | a debug / test build that logs HTTP through **PrettyDioLogger** (`pretty_dio_logger`) to logcat | API evidence **and** environment detection | section C.1 |

Not needed: Flutter SDK (unless you build the app yourself), any Python package, any LLM API key.

---

## B. Installation

Installing the plugin gives you the skill, its scripts, schemas, templates, references and self-test.
It does **not** install ARTEMIS, register any MCP server, install `adb` or connect a device — those
are machine set-up steps (B.4 and section A). Full install / update / uninstall reference: `INSTALL.md`
in the repository root.

### B.1 Access

The marketplace is a private Azure DevOps git repository. Claude Code clones it with your normal git
credentials (Git Credential Manager on Windows). Check that plain git can read it first — it must
not ask for anything you cannot answer:

```
git ls-remote https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa
```

Never put a token or password in the URL or in any file.

### B.2 Add the marketplace and install the plugin

In a terminal (or the same commands with a leading `/` inside Claude Code):

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa
claude plugin install artemis-flutter-qa@artemis-flutter-qa
```

Then restart Claude Code so the session loads it. Check:

```
claude plugin list
```

shows `artemis-flutter-qa@artemis-flutter-qa`, version `1.0.0`, enabled. The installed folder — what
this guide calls `<skill>` — is the `installPath` printed by `claude plugin list --json` (normally
`~/.claude/plugins/cache/artemis-flutter-qa/artemis-flutter-qa/1.0.0`). Inside Claude Code the skill
refers to the same folder as `${CLAUDE_PLUGIN_ROOT}` and runs the scripts from there; you never copy
anything into your project. Do not edit files under `<skill>`: an update replaces the folder.

### B.3 Self-test the plugin (no device, no network)

From your project root, with `<skill>` replaced by the `installPath`:

```
python -I -B -X utf8 -m unittest discover -s "<skill>/tests"
```

Expected: `Ran 193 tests …` and the last line `OK` (tests that need `git` are reported as skipped,
never passed, if git is missing). Run it once now and again after you create your profile (C.3): it
must stay `OK`.

The guard test `test_no_project_specific_terms` derives the distinctive terms of every profile it
finds in your repository (app id, display name, report prefix, tenant header, hosts) and fails if one
of them occurs in the plugin — that would mean project data leaked into the shared plugin. Generic
environment and infrastructure labels such as `uat-api`, `qa`, `cms` or `api-v2` are not project
terms (fixed in 1.0.0; the handover package reported them as a false positive). If it fails after
you create your profile, the output names the term and the plugin file: report it, do not edit the
plugin.

### B.4 Register the ARTEMIS MCP servers (machine configuration, outside the repo)

`<skill>/templates/mcp.json` shows the two servers. Its placeholders:

| Placeholder | Replace with |
|---|---|
| `<ARTEMIS_DIR>` | the folder where ARTEMIS is installed on **your** machine |
| `<PYTHON>` | ARTEMIS's virtual-environment Python: `<ARTEMIS_DIR>\.venv\Scripts\python.exe` (Windows) or `<ARTEMIS_DIR>/.venv/bin/python` (macOS / Linux) |

Register both at user scope (recommended; never in the repository):

```
claude mcp add artemis -s user -e PYTHONUNBUFFERED=1 -e PYTHONPATH=<ARTEMIS_DIR> -- <PYTHON> -m mcp_server
claude mcp add artemis-adb -s user -e PYTHONPATH=<ARTEMIS_DIR> -- <PYTHON> -m artemis.mcp.adb_server
```

Alternatively put the `mcpServers` block of `<skill>/templates/mcp.json`, with the placeholders replaced, into
your machine's own MCP configuration. Never commit a filled copy, and never add an LLM key: this
skill never uses one.

Verify:

1. `claude mcp list` → `artemis` and `artemis-adb` both connected.
2. In Claude Code, `/mcp` shows both servers; if one is not connected, choose it → Reconnect.
3. In a Claude Code session, ask Claude: *"Run mobile_diagnose."* The verdict must be `ready` or
   `degraded`. **Ignore LLM-credential findings** (they only concern `mobile_run_task`, which this
   skill never calls). `degraded` means an optional feature is off; it is enough.

ARTEMIS reads its `.env` and configuration when a server starts: after any change, reconnect
(`/mcp`). A device pin in that configuration (`ARTEMIS_DEVICE_ID`, `ANDROID_SERIAL`,
`ADB_DEVICE_SERIAL`) is **not** proof of the target device; the device gate (section D.4) is.

### B.5 Check that Claude Code sees the skill

- Open Claude Code in your project root. Type `/` — `artemis-flutter-qa:flutter-qa` appears in the
  list (plugin skills are namespaced with the plugin name).
- Type `/artemis-flutter-qa:flutter-qa` and send it (you may add your request in the same message,
  for example `/artemis-flutter-qa:flutter-qa Onboard this project.`). Claude loads the skill and
  answers following it.

### B.6 `disable-model-invocation: true` — what it means

The skill's `SKILL.md` front matter sets `disable-model-invocation: true`. Claude **never loads the
skill by itself** because a request looks like QA work; it is loaded only when **you** type
`/artemis-flutter-qa:flutter-qa`. This is deliberate: a QA run touches a device and a backend, so it starts only on an
explicit request. Leave the setting as it is.

---

## C. Project onboarding

Onboarding builds your project package (`<package>/`). It happens once, then is updated when your
documents change. Detailed rules: `<skill>/references/03-onboarding.md` to `08-test-case-review.md`.

### C.1 What your project must provide

| Item | Required | Notes |
|---|---|---|
| A git repository | yes | run data must be git-ignored before the first run |
| Android application id | yes | `[project] app_id` |
| Backend hosts: which are test environments, which are **production**, which can be ignored (CMS, analytics) | yes | only **you** classify hosts; the skill never guesses |
| A test build that logs HTTP with PrettyDioLogger to logcat | yes, for a run | with `capture.adapter = "none"` there is no API evidence and no environment detection, so `collect_api_log.py` and therefore `init_run.py create` cannot work |
| Requirement documents in Markdown (Business Logic, User Flow, decisions, API docs) | yes | each testable statement needs a **stable ID** (for example `ORD-01`) |
| A test-case catalog in Markdown with stable IDs | yes, or let Claude generate one | section C.4 |
| A person who can approve requirement statements | yes | approvals unlock expected results (Gate 2) |
| A test account on the test environment | yes | described in words only; credentials never go into files or the chat |

### C.2 Discovery (read-only)

```
python -I -B -X utf8 <skill>/scripts/discover_project.py --root . --out <package>/index/discovery.json --md <package>/index/discovery.md
```

It prints one summary line and **one question**: which of the candidate hosts are test
environments, which are production, which can be ignored. `discovery.md` lists per app: name,
version, Flutter version, application id and flavors, HTTP libraries and the capture adapter
candidate (`pretty_dio` when `pretty_dio_logger` is used), candidate hosts (commented-out references
counted separately); plus your Markdown documents with their ID prefixes, existing catalog
candidates, `.env` files **by key name only** (values are never read), and existing `.qa` profiles.

### C.3 Create the project profile

1. Copy `<skill>/templates/project.toml` to `<package>/project.toml`.
2. Fill it from discovery and from **your** answers. The keys (all defined in
   `<skill>/schemas/project.schema.json`; an unknown key is an error):

| Section / key | Required | Content |
|---|---|---|
| `schema_version` | yes | `1` |
| `[project]` `app_id`, `display_name`, `platform` | yes | application id, a display name, `"android"` |
| `[environments]` `default`, `production_hosts` | yes | `default` must be one of the targets; `production_hosts` must not be empty (a domain covers its subdomains) |
| `[environments]` `ignored_host_prefixes` | no | hosts starting with these are skipped (never a host containing a production domain) |
| `[environments.targets.<name>]` `hosts`, `requires_approval` | yes (at least one target) | exact backend hosts, no scheme, no port; `requires_approval = true` means every run on it needs your explicit approval |
| `[runs]` `dir` | yes | run-data folder, for example `"qa"` — must be git-ignored |
| `[sources]` `docs`, `catalogs` | for readiness and runs | section C.4 |
| `[catalog]` `id_prefix`, `dir` | for generated catalogs | generated IDs are `<id_prefix>-TC-NNN` (this is what `catalog_lint.py` enforces); `dir` is relative to `<package>` |
| `[capture]` `adapter`, `keep_headers`, `tenant_header` | `adapter` yes | `"pretty_dio"` or `"none"`; headers kept in evidence; optional tenant header |
| `[report]` `name_prefix` | yes | used in report and Postman file names |
| `[safety]` `no_send` | no | endpoints marked **DO NOT SEND** in the Postman handoff |
| `[build]` `instructions`, `flutter_version` | no | how to get the right build |
| `[account]` `description` | no | the test account in words (no phone, ID, password or token) |
| `[credentials]` `env_vars` | no | **names** of environment variables only, never values |

The template intentionally fails the check until `production_hosts` is filled (fail-closed).

3. Check it:

```
python -I -B -X utf8 <skill>/scripts/qa_profile.py check [--app <app>]
```

Expected: `PROFILE OK: .qa/project.toml (schema 1, app <app id>, environments <names>)`, exit 0.

4. Classify every candidate host from discovery and show the table to the person who owns the
   environments:

```
python -I -B -X utf8 <skill>/scripts/qa_profile.py host <host> [--app <app>]
```

| Output | Exit | Meaning |
|---|---|---|
| `ENV:<name>` | 0 | exact host of a test environment |
| `IGNORED` | 0 | matches an ignored prefix |
| `PRODUCTION` | 4 | a production domain or a subdomain of it → never tested |
| `UNKNOWN` | 3 | anything else → a run that hits it STOPs |

Matching rule: trim, lower-case, drop the port; production first (trailing dot ignored), then
ignored prefixes, then exact environment hosts; anything else is unknown. There is no substring
matching (`myapi.example.com` is not `api.example.com`).

**Pitfall — a production entry covers all its subdomains.** If your test host is a subdomain of a
domain you list as production, it becomes production. Example: `production_hosts = ["acme.example"]`
makes `uat-api.acme.example` production, and the check fails with
`environments.targets.uat.hosts: 'uat-api.acme.example' is classified as production by production_hosts`.
List the exact production API host instead (`["api.acme.example"]`): then `api.acme.example` and
`v2.api.acme.example` are `PRODUCTION`, `uat-api.acme.example` is `ENV:uat`, and the bare
`acme.example` is `UNKNOWN` (a run that hits it STOPs). Decide this with the environment owner.

5. Make `<runs.dir>` git-ignored in **your** repository (for example a line `qa/` in `.gitignore`) —
   your decision; the skill never edits `.gitignore`. Verify: `git check-ignore -v qa/x` prints the
   rule. Without it, `device_gate.py`, `init_run.py` and `collect_api_log.py` refuse to write run data.

### C.4 Identify your User Flow and Business Logic, and register them

Who decides what (`<skill>/skills/flutter-qa/SKILL.md`, "Source responsibilities"):

| Source (`kind`) | Decides |
|---|---|
| Business Logic (`business_logic`) | rules, validations, calculations, permissions, states, outcomes, messages |
| User Flow (`user_flow`) | screen sequence, navigation, interactions, entry and exit, Back |
| Product decisions (`decisions`) | updates or overrides earlier requirements, only within what the decision states |
| API documentation (`api`) | the backend contract — never expected UI behavior |
| Code and observed behavior | the implementation only — **never an expected result** |

Register each document in `[sources] docs`:

```toml
[sources]
docs = [
  { id = "bl", kind = "business_logic", path = "docs/business-logic.md", id_patterns = ['\bORD-\d{2}\b'], status_hint = "unknown" },
  { id = "uf", kind = "user_flow", path = "docs/user-flow.md", id_patterns = ['\bUF-\d{2}\b'], status_hint = "unknown" },
  { id = "decisions", kind = "decisions", path = "docs/decisions.md", id_patterns = ['\bDEC-\d{2}\b'], status_hint = "unknown" },
]
```

- `id_patterns` are regular expressions for the statement IDs, with `\b` boundaries. Use TOML
  **single-quoted** strings (`'...'`) so backslashes stay literal.
- `status_hint` is `unknown` (approval not yet known) or `observed` (written from code or a device
  walk-through: usable for steps, never for expected results). `approved` is never a hint: approval
  lives only in `<package>/approvals.md`.
- `path` may be a glob.
- A statement's text is its **block**: a heading's whole section, a table row, or a list item with
  its continuation. Its hash is what gets approved, so an edit makes the approval outdated.

If your documents have no statement IDs, the skill cannot trace or approve anything. Either your
document owners add IDs, or Claude drafts statements for one feature at a time
(`<skill>/references/05-doc-drafting.md`, `templates/draft.md`, checked by
`draft_lint.py [--app <app>]`) for a human to approve. Claude never edits your original documents.

### C.5 Prepare the test-case catalog and link it to the rules

**Option 1 — an existing catalog (read-only).** Register it:

```toml
catalogs = [
  { id = "orders", feature = "Orders", path = "docs/qa/orders-test-cases.md", tc_id_pattern = '\bTC-ORD-\d{3}\b', read_only = true },
]
```

A test case is linked to its rules **by the requirement IDs written in its own block** (heading
section or table row). Two formats work:

```markdown
### TC-ORD-001 — Orders list loads

| Field | Value |
|---|---|
| Requirements | ORD-01 |
| Steps | 1. Open Orders |
| Expected | Orders are listed newest first. [ORD-01] |
```

or one table row per case:

```markdown
| ID | Title | Refs |
|---|---|---|
| TC-ORD-001 | Orders list loads | ORD-01 |
```

The heading format is reviewed field by field (`catalog_lint.py --existing <id>` looks for an
`Expected…` field); table-row cases are counted and flagged `no field table`. A case that cites no
requirement ID is **BLOCKED** (no approved source, no expected result).

**Option 2 — a generated catalog.** Claude writes one file per feature in
`<package>/<catalog.dir>/` from `templates/catalog-feature.md` (fields in
`schemas/catalog.schema.json`: Feature, Type, Priority, Requirements, Preconditions, Test Data,
Steps, Steps Sources, Expected Result, Expected Sources, Mutation, Status, Notes). Check:

```
python -I -B -X utf8 <skill>/scripts/catalog_lint.py [--app <app>]
```

then register the generated files in `[sources] catalogs`.

**Scope by feature.** Each catalog has an `id` and a `feature`. Choosing "feature A", "feature B" or
"both" is choosing catalog IDs: `--catalog <id>` once, or repeated. (In the project the skill was
built on, the two scopes were two catalogs named after their features; your catalogs and names
are your own.)

#### Test-case IDs: existing catalog vs generated catalog

Two kinds of catalog exist, and their IDs follow different rules:

| | Existing catalog (yours, registered read-only) | Generated catalog (written by Claude in `<package>/<catalog.dir>/`) |
|---|---|---|
| Who sets the format | you: `tc_id_pattern` of the catalog in `[sources] catalogs` | fixed: `<id_prefix>-TC-NNN`, `id_prefix` from `[catalog]`, exactly three digits |
| What checks it | `index_sources.py` indexes every ID that matches the pattern; `catalog_lint.py --existing <id>` reviews the cases; Claude never renames them | `catalog_lint.py` (without `--existing`) rejects any other format |
| Example | `SL-TC-001` with `tc_id_pattern = '\bSL-TC-\d{3}\b'` (the fixture below); `TC-ORD-001` with `'\bTC-ORD-\d{3}\b'` (the example above) is just as valid | `SL-TC-004` accepted; `SL-ORD-005` rejected |

Actual output on the plugin's own fixture (`<skill>/tests/fixtures/app_b/`, profile `id_prefix = "SL"`,
existing catalog `docs/qa-test-cases.md` with `SL-TC-001` … `SL-TC-003`), after adding a generated file
`.qa/catalog/orders.md` with two cases, `SL-TC-004` and `SL-ORD-005`:

```
$ python -I -B -X utf8 <skill>/scripts/catalog_lint.py --existing existing
catalog existing (read-only): 3 cases; duplicates 0; no field table 3; no expected field 0; cites no requirement 0; expected field mentions code (review) 0; expected cites observed IDs 0

$ python -I -B -X utf8 <skill>/scripts/catalog_lint.py
.qa\catalog\orders.md: 2 cases (proposed 2, ready 0, blocked 0); 1 problem(s)
  - .qa/catalog/orders.md:21 SL-ORD-005: ID must look like SL-TC-001
```

(exit 1 for the second command). The trace links requirements to the existing IDs unchanged —
`trace.json` coverage: `ORD-01 → SL-TC-001`, `ORD-02 → SL-TC-002`, `ORD-03 → SL-TC-003`.

**Execution uses the case ID as it is; there is no separate execution ID.** The approved scope lists
catalog IDs; `collect_api_log.py stop <TC-ID>` writes `<QA_DIR>/evidence/<TC-ID>/`; the `scenario`
entry in `results.json` has the same `id`; the reports show that ID. Two other kinds of ID appear in a
run and are **not** test cases: `ENV-CHECK` (the environment capture, `evidence/ENV-CHECK/`) and the
pre-run checks `PRE-01`, `PRE-02`, … (`run.preflight`).

IDs are stable and never reused (`<skill>/references/07-test-case-generation.md`). `catalog_lint.py`
checks duplicates within each generated file only, so when a generated catalog uses the same prefix
as an existing one (as the fixture does), make sure a generated number does not repeat an existing ID.

### C.6 Build the index (and rebuild it after every document change)

```
python -I -B -X utf8 <skill>/scripts/index_sources.py [--app <app>] --out <package>/index/sources.json
```

Expected: one line per source, e.g. `doc bl: 1 file(s), 4 sections, 5 IDs`. Exit 1 = a listed path
matches no file. A source with 0 IDs has no or a wrong `id_patterns`.

Look up where an ID is defined (Claude uses this instead of reading whole documents):

```
python -I -B -X utf8 <skill>/scripts/index_sources.py --index <package>/index/sources.json --lookup ORD-03 [--defined-only]
```

### C.7 Readiness (Gate 1) and approvals (Gate 2)

```
python -I -B -X utf8 <skill>/scripts/readiness_check.py check [--app <app>] [--catalog <id> ...] [--tc <id> ...]
```

Writes `<package>/readiness/readiness.json` and `readiness-report.md`. Exit 0 = all selected cases
READY; 1 = some BLOCKED (with one question per blocking item, ordered by how many cases it unblocks);
2 = input problem (for example a stale index), nothing written.

Requirement states: READY, PARTIAL (contains TBD / TBC / TODO / "to be decided|confirmed|defined"),
MISSING, CONFLICTING, OUTDATED/UNKNOWN APPROVAL, NOT APPLICABLE. **On a new project every case is
BLOCKED until statements are approved** — that is expected.

Approving a statement (only after the approver explicitly approved **that** statement):

1. Get its hash: `python -I -B -X utf8 <skill>/scripts/readiness_check.py hash ORD-01 [ORD-02 ...] [--app <app>]`
2. Copy `<skill>/templates/approvals.md` to `<package>/approvals.md` (once) and add one row per ID:

```
| ORD-01 | bl | requirement | Product owner <name> | 2026-12-13 | <12-char hash> | |
```

Columns: Statement ID, Source (the profile source id), Scope (`requirement`, or `steps-only` which
never gives an expected result), Approver, Date, Hash, Note. One ID per row; "all", ranges and lists
are rejected. Re-run `readiness_check.py check` after every change.

### C.8 Missing or conflicting requirements

- **Missing / ambiguous** → a question in `<package>/open-questions.md`
  (`templates/open-questions.md`); the affected cases stay BLOCKED. Nothing is filled in by guessing.
- **Conflict** (User Flow and Business Logic, or two documents, make incompatible claims) → a row in
  `<package>/conflicts.md` (`templates/conflicts.md`): `CF-01`, the IDs, both claims, `open`. Every
  requirement in an open conflict is CONFLICTING. Only an approved product decision, cited by its ID
  in `Resolved by`, resolves it — never document order, file date or what the code does.
- **Implementation differs from an approved rule** → `<package>/discrepancies.md`
  (`templates/discrepancies.md`); the approved rule stays the expected result.
- **A case that does not need a document type** → `<package>/readiness.toml`
  (`templates/readiness.toml`): `[[not_applicable]]` with `test_case`, `kind` and a written `reason`.
  `[needs]` adds a type a case needs (for example `user_flow` for a navigation check).
- **Coverage** (Gate 3):
  `python -I -B -X utf8 <skill>/scripts/trace_index.py [--app <app>] --catalog <id> [--requirements-from <doc id> ...]`
  writes `<package>/review/trace.json` and `coverage-report.md`. A GAP is closed only by a test case
  or a row in `<package>/coverage.md` (`templates/coverage.md`) with a decision, a reason and who decided.
- After a document change: rebuild the index, then
  `python -I -B -X utf8 <skill>/scripts/changes.py diff [--app <app>]` lists what changed and which
  cases to re-analyze (take `changes.py snapshot` after each analysis).

### C.9 Why you must not reuse another project's profile or catalog

A profile encodes one project's facts: its application id, **its production hosts** (the only thing
that stops a run against production), its test hosts, its document IDs and its catalogs. Copied to
your project it would:

- classify **your** production host as `UNKNOWN` or worse, depending on what it lists — the
  production protection would not describe your system;
- point at documents and catalogs that do not exist in your repository (index exit 1) or, if copied
  too, at rules that are not your product's — every expected result would be wrong;
- carry approvals and hashes that nobody in your project gave.

Always start from `<skill>/templates/project.toml` and your own documents. This plugin therefore
contains no project profile, catalog or approval of any real project; the only sample is the
synthetic fixture under `<skill>/tests/fixtures/app_b/` (example domains only), used by the
self-test.

---

## D. Test execution

You drive it in conversation. Claude runs the commands below and asks you at each gate. Details:
`<skill>/references/09-execution.md` and `02-artemis-tools.md`.

### D.1 Start

```
/artemis-flutter-qa:flutter-qa Run a QA cycle on catalog <id> using the test build installed on my device.
```

Claude first runs `qa_profile.py check` (must be `PROFILE OK`; a missing or invalid profile stops
everything).

### D.2 Scope (features) and mutations — Gate 4

1. Claude runs `readiness_check.py check --catalog <id> [--catalog <id2>]` for the scope you chose
   (one feature catalog, another, or both) and lists READY cases; BLOCKED cases are listed with
   their reason and are not run.
2. Claude lists every mutation the cases imply (create / edit / cancel / delete), what data it
   touches and whether it can be undone. **Payment is never in scope**: no Pay button, no card data,
   no gateway transaction.
3. You approve the scenario list and each mutation once. Claude writes them to
   `<QA_DIR>/scope.md` once the run folder exists. Anything outside it goes back to you.

### D.3 Device selection — the device gate

```
python -I -B -X utf8 <skill>/scripts/device_gate.py list
python -I -B -X utf8 <skill>/scripts/device_gate.py full --method c --qa-dir <runs.dir>/_staging
python -I -B -X utf8 <skill>/scripts/device_gate.py full --method a --serial <serial> --artemis-confirmed --qa-dir <runs.dir>/_staging
python -I -B -X utf8 <skill>/scripts/device_gate.py quick --qa-dir <QA_DIR>
```

- **Method (c)** (any ARTEMIS build): exactly **one** line in `adb devices -l`, in state `device`.
  Simplest: connect only the test device.
- **Method (a)**: your ARTEMIS build has `artemis-adb list_devices` / `select_device`; Claude selects
  the target with them, sees it confirmed, and only then passes `--artemis-confirmed`.
- Any other line (another device, `unauthorized`, `offline`) is ambiguity → STOP (exit 3). Claude shows
  every line and asks you which device, or to disconnect the others. It never assumes the first one.
- `full` writes `device_state.json`; `quick` (one line) runs at the start of every scenario and before
  every approved mutation. The check is redone after an MCP reconnect, `/clear`, compaction, resume
  or a device change.
- If `ANDROID_SERIAL` is set it must equal the verified device.

### D.4 Environment detection and environment approval

The environment is **not chosen by a flag**: it is read from the host the installed app actually
calls. To test another environment, install a build that points to it.

```
python -I -B -X utf8 <skill>/scripts/collect_api_log.py start --qa-dir <runs.dir>/_staging
   (Claude opens the app's first screen with artemis-adb launch_app)
python -I -B -X utf8 <skill>/scripts/collect_api_log.py stop ENV-CHECK --qa-dir <runs.dir>/_staging
python -I -B -X utf8 <skill>/scripts/init_run.py create [--app <app>] [--env-approved <env>]
```

`init_run.py create` prints:

```
Environment: <env> | API host(s): <host> | tenant: -
Run folder: <runs.dir>/run-YYYY-MM-DD-<env>
export QA_DIR=<runs.dir>/run-YYYY-MM-DD-<env>
```

It refuses (and creates nothing) when the capture hit a **production** host (exit 4, `STOP: production
host [...] in ENV-CHECK. Do not test.`), an unknown host or more than one environment (exit 3), an
environment with `requires_approval = true` without `--env-approved <env>` (exit 3), or when
`<runs.dir>` is not git-ignored (exit 2). `--env-approved <env>` is passed **only after you approved
that environment for this run**. `--resume` re-opens an existing run folder.

### D.5 Pre-run checks (PRE)

Claude records pre-run checks — build version (read-only `adb shell dumpsys package <app id>`),
account, environment, device and ARTEMIS tools — as `preflight` entries:

```
python -I -B -X utf8 <skill>/scripts/append_result.py <QA_DIR> preflight --json <entry.json>
```

Statuses: PASS, FAIL, PARTIAL, NOT CAPTURED (a value that could not be read is never guessed).
Example entry: `{"id": "PRE-01", "title": "Build version", "status": "PASS", "source": "dumpsys package"}`.

**When a precondition fails, testing does not go on by itself.** STOP conditions of the skill:
production or unknown host; device gate failure; a payment step that would need a submit; an
unapproved mutation is the only way forward; repeated tool errors after one `mobile_diagnose` and two
retries. A scenario that cannot reach its preconditions is recorded BLOCKED (or NOT TESTED when the
data state it needs did not exist) with the reason and evidence — never PASS.

### D.6 Each scenario

1. `device_gate.py quick --qa-dir <QA_DIR>` (mismatch → full check; failure → STOP).
2. `collect_api_log.py start --qa-dir <QA_DIR>`.
3. Steps with the per-step loop: observe (screenshot + hierarchy) → decide from the approved expected
   result → act through `artemis-adb` → let the UI settle → observe again. A tool's "Success" is never
   taken as proof. A submit button is never tapped twice.
4. Screenshots of each important state and of every failure are saved under
   `<QA_DIR>/evidence/<TC-ID>/` and cited in results as `<runs.dir>/run-…/evidence/<TC-ID>/<file>`.
5. `collect_api_log.py stop <TC-ID> --qa-dir <QA_DIR>` → `evidence/<TC-ID>/api.json` + `api.log`
   (redacted: Authorization / bearer values, JWTs, password / otp / token fields; raw logcat is never
   written), a one-line-per-call summary, and a host check against the run's environment.
6. Open only the call that matters:
   `python -I -B -X utf8 <skill>/scripts/api_query.py <QA_DIR>/evidence/<TC-ID> [--path …] [--failed] [--slow MS] [--show N]`.
7. Decide the status from screen **and** API against the quoted expected result, then persist at once:
   `append_result.py <QA_DIR> scenario --json <entry.json>` (`defect` and `side_effect` the same way).

Results (`<skill>/references/statuses.md`):

| Status | When |
|---|---|
| PASS | matches the quoted expected result; screen and API checked; driven on the device |
| FAIL | contradicts the approved requirement; needs steps, expected (quoted) / actual, a screenshot, API and/or code evidence, owner (Backend / Flutter / Shared / Product / Environment — never Unknown) and severity (Critical / Major / Minor / Low), and requirement refs |
| BLOCKED | could not reach or finish the step (prior failure, environment, requirement not ready) |
| NEEDS MORE EVIDENCE | looks wrong, but the evidence cannot prove what or who |
| NOT TESTED | the data state the case needs did not exist |
| NOT APPLICABLE | a conditional step the app did not present |
| NOT RUN | in scope but not executed |

`append_result.py` rejects (exit 1, nothing written) an invalid entry: a PASS / FAIL without
`device_executed: true`, a FAIL without its record fields, anything that looks like a secret.
Phone numbers and names in evidence are allowed. An existing ID is replaced only with
`--replace --reason "why"` (logged in `revision_log`).

Resume: everything is on disk (`scope.md`, `results.json`, `run_env.json`, `device_state.json`).
After `/clear` or a reconnect, Claude re-runs the full device check and continues with the first
scenario in `scope.md` that has no result. Claude suggests `/clear` after about 8 scenarios.

---

## E. Reports and outputs

Build in this fixed order; each must exit 0 before the next:

```
python -I -B -X utf8 <skill>/scripts/append_result.py <QA_DIR> check
python -I -B -X utf8 <skill>/scripts/render_report.py <QA_DIR>/results.json <QA_DIR>/report
python -I -B -X utf8 <skill>/scripts/build_final_report.py <QA_DIR> [--app <app>]
python -I -B -X utf8 <skill>/scripts/build_postman.py <QA_DIR> [--app <app>]
```

Optional, only when you ask for it:

```
python -I -B -X utf8 <skill>/scripts/build_perf_report.py <QA_DIR> --authorized-by "<who>" [--app <app>]
```

| Output | Path | How to read it |
|---|---|---|
| Results data | `<QA_DIR>/results.json` | the single source of every report: `run` (environment, build, preflight, side effects, limitations) and `scenarios`, `defects`, … (shape: `schemas/results.schema.json`). Never edit reports; fix the data and rebuild |
| Run metadata | `<QA_DIR>/run_env.json`, `device_state.json`, `scope.md` | detected environment and hosts; the verified device; approved scope and mutations |
| Screenshots | `<QA_DIR>/evidence/<TC-ID>/*.png / *.jpg` | the screens behind each verdict |
| API evidence | `<QA_DIR>/evidence/<TC-ID>/api.json` and `api.log`; `evidence/ENV-CHECK/` | parsed, redacted calls (method, url, host, path, status, ms, kept headers, bodies) and Flutter errors; read with `api_query.py` |
| QA report | `<QA_DIR>/report/summary.html`, one `<suite>.html` per suite, `validation.json` | open the HTML in a browser. `render_report.py` prints `VALIDATION: PASSED - 0 error(s), N warning(s)` or `FAILED` with the errors; details in `validation.json`. Warnings such as `[run] limitations (run.limitations) not recorded` name run-block fields that were not filled — fill them in `results.json` for a complete report; errors must be 0 |
| Final QA report | `<QA_DIR>/<name_prefix>_Final_QA_Report_<ENV>_<date>.html` (+ `.check.json`) | one self-contained file: cycle blockers first, per suite totals, coverage, pass rate, every FAIL with defect, owner, severity, quoted expected, actual and evidence. `--map` prints which case owns each screenshot / call and writes nothing |
| Postman handoff | `<QA_DIR>/Postman/<ENV>_Failed_Requests.postman_collection.json` + `README.md` | the failed calls for the Backend team to **read**. Never send them. `no_send` endpoints carry their DO NOT SEND message. Refused for a production or unknown host. A run without failed calls gives `0 requests, 0 folders` (exit 0) |
| Performance report (separate) | `<QA_DIR>/perf/perf.json`, `perf/perf-report.html` | per call FAST ≤ 2000 ms, MEDIUM ≤ 5000 ms, SLOW > 5000 ms, NOT MEASURED without timing; per endpoint min / median / max. Navigation and screen-load time are NOT MEASURED. A SLOW call is a finding, not a FAIL; never part of the QA report |
| Usage report (tokens) | where you point `--out` | see below |
| Onboarding outputs | `<package>/index/` (discovery, `sources.json`, `manifest.json`), `<package>/readiness/`, `<package>/review/` | readiness and coverage reports in Markdown |

**Usage report.** Token usage of a Claude Code session, from its transcript:

```
python -I -B -X utf8 <skill>/scripts/usage_report.py <session>.jsonl [--subagents-dir DIR | --no-subagents] [--since ISO] [--until ISO] [--out FILE.json]
```

On the Claude Code version used to build this plugin, transcripts are stored under
`~/.claude/projects/<project folder name with separators replaced by ->/<session id>.jsonl`, with
subagents in `<session id>/subagents/` (found automatically). It prints the main session and the
subagents separately (requests, uncached input, cache read, cache creation, processed input,
output, total), flags multi-iteration requests, and a byte-size proxy labelled as such. Tokens are
not cost; compare only the same task on the same model.

**Cleanup** at the end of a session (dry run first; never touches evidence, results or reports):

```
python -I -B -X utf8 <skill>/scripts/cleanup_run.py [--app <app>]
python -I -B -X utf8 <skill>/scripts/cleanup_run.py [--app <app>] --apply
```

---

## F. Troubleshooting

**Exit codes.** Every script follows the same convention (each script lists its own in its header):

| Exit code | Meaning | Examples |
|---|---|---|
| `0` | OK | `PROFILE OK`; every selected case READY; report built |
| `1` | findings to review, or an entry / profile rejected | `readiness_check.py`: some cases BLOCKED; `trace_index.py`: gaps; `catalog_lint.py`: problems; `index_sources.py`: a source path matches no file; `append_result.py`: entry invalid (nothing written); `render_report.py`: validation errors |
| `2` | usage, input or set-up problem | profile not found; index missing or stale; `<runs.dir>` not git-ignored; adb or folder problem |
| `3` | **STOP** — not proven or not allowed | unknown backend host; device not proven, ambiguous or changed; environment mixed, mismatched or not approved |
| `4` | **STOP — production** | `qa_profile.py host` → `PRODUCTION`; production host in `ENV-CHECK` (`collect_api_log.py`, `init_run.py`) |

One exception: `build_postman.py` refuses a production or non-environment host with a `STOP: …`
message and exit 1.

| Symptom | Cause | Fix |
|---|---|---|
| `artemis-adb` tools missing in the session, or ARTEMIS "does not work" | server not started / not reconnected | `claude mcp list`; `/mcp` → `artemis-adb` (or `artemis`) → Reconnect, or restart Claude Code. Then ask Claude to run `mobile_diagnose`; `mobile_diagnose(attempt_fix=true)` lets ARTEMIS repair ADB keys, restart the ADB server, clear stale locks, install the accessibility helper. Claude never falls back to raw `adb shell input` |
| `mobile_diagnose` reports a missing Gemini / LLM key | irrelevant for this skill | ignore it; never add a key |
| `device_gate.py`: `STOP: device not proven - …` (exit 3) | zero devices, more than one line, or a device `unauthorized` / `offline` | keep exactly one authorized device (method c), or use method (a); accept the USB debugging prompt on the phone; emulators: ask Claude for `mobile_diagnose(launch_avd="<name>")` |
| `STOP: ANDROID_SERIAL=… differs from the verified device` | a shell variable pins another device | unset it or set it to the verified serial |
| `ERROR: --qa-dir "…" must be qa/_staging or qa/run-YYYY-MM-DD-<env>.` | wrong folder | use `<runs.dir>/_staging` before `init_run`, the printed `QA_DIR` after |
| `ERROR: QA_DIR is not set …` | `collect_api_log.py` without `--qa-dir` / `QA_DIR` | pass `--qa-dir` |
| `STOP: production host [...] in ENV-CHECK. Do not test.` (exit 4) | the installed build calls production | install a test build; never continue |
| `ERROR: unknown backend host(s) …` (exit 3) | host not in the profile | ask the environment owner; add it to the profile only from their answer, re-check with `qa_profile.py host` |
| `STOP: environment "<env>" requires the user's explicit approval for this run` | `requires_approval = true` | approve that environment for this run; Claude then passes `--env-approved <env>` |
| `ERROR: no capture at …/ENV-CHECK/api.json` | the ENV-CHECK capture was not taken or found no call | run `collect_api_log.py start`, open the app, `stop ENV-CHECK` |
| capture shows no calls / `ERROR: capture adapter "none" …` | the build does not log through PrettyDioLogger, logger disabled in that build, or `adapter = "none"` | install a debug / test build with `PrettyDioLogger` active (request headers and bodies on); set `capture.adapter = "pretty_dio"` |
| `ERROR: project profile problem: no project profile found under .\.qa …` | wrong working directory or no profile | run from the project root; create `<package>/project.toml`; add `--app <app>` in a monorepo |
| `PROFILE INVALID: … - N problem(s)` | schema or rule violation (e.g. `environments.production_hosts: needs at least 1 item(s)`, an unknown key, a secret-like value) | fix each listed key; unknown keys must match `schemas/project.schema.json` |
| `ERROR: … is not confirmed git-ignored` / `runs folder not confirmed git-ignored` / cleanup `GIT SAFETY` | `<runs.dir>` is not ignored, or the project is not a git work tree | add the ignore rule in your repo (your decision), verify with `git check-ignore -v <runs.dir>/x` |
| `index_sources.py` exit 1 | a `path` in `[sources]` matches no file | fix the path |
| `readiness_check.py` exit 2: `no source index at …` or stale index | index missing or older than the documents | rebuild with `index_sources.py --out <package>/index/sources.json` |
| every case BLOCKED: `OUTDATED/UNKNOWN APPROVAL` | no approval rows, or the statement changed after approval | approver approves by ID; add rows with the current `readiness_check.py hash` |
| cases BLOCKED: `cites no requirement ID` | the catalog row/section has no requirement ID matching an `id_patterns` | add IDs in the catalog (its owner) or fix `id_patterns` |
| `index_sources.py --lookup` → `--lookup needs --index <existing sources.json>` | `--index` missing | pass `--index <package>/index/sources.json` |
| `append_result.py` exit 1 (`PASS without device execution`, `FAIL record missing …`, `looks like a secret`) | the entry breaks a rule | fix the entry; never force it |
| `append_result.py`: `not a run folder created by init_run.py (no run_env.json)` | wrong `<QA_DIR>` | use the folder `init_run.py create` printed |
| `render_report.py` reports ERRORs | missing evidence file, FAIL fields, status values, API call not found in a capture | fix `results.json` / evidence, run again; never patch the HTML |
| `build_postman.py`: `STOP: <host> is production` / `is not an environment host` | the run's host is not a test environment | expected protection; fix the profile only from the environment owner's answer |

---

## Hard rules you will see Claude follow

No `mobile_run_task` / autonomous agent; no LLM key; read-only adb only; never production; no
payment; mutations only after your approval; no secrets in files, evidence or reports; no expected
result without an approved source; no code or configuration changes (including `.gitignore`, MCP,
ARTEMIS) without your approval; no action on an unverified device; reports only from scripts; the
Postman collection is never sent; performance stays separate. Full list: `<skill>/skills/flutter-qa/SKILL.md`.
