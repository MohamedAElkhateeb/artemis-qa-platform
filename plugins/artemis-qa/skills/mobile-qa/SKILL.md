---
name: mobile-qa
description: Generic, project-independent mobile QA for Flutter and React Native apps on Android, with Claude as the test brain and ARTEMIS (artemis-adb) as the device layer. Onboards a project from its .qa profile, gates on documentation readiness, drafts and reviews requirements, generates or reviews a test-case catalog with traceability, executes approved scenarios with evidence, and produces the QA report, the Postman handoff and a separate performance report. Invoke explicitly with /artemis-qa:mobile-qa.
disable-model-invocation: true
---

# mobile-qa — generic Flutter and React Native QA (Core)

Core rules version: 1 (2026-12-10).

> **Status:** every stage below has its reference and scripts. Load a reference only when its stage
> starts. A project's own QA skill, if it has one, stays in use until the user approves switching
> it to this skill.

**Paths (plugin).** The Core is the plugin folder `${CLAUDE_PLUGIN_ROOT}`. Every Core path in this
file, the references and the script docstrings — `references/…`, `scripts/…`, `templates/…`,
`schemas/…`, and `<skill>/…` — is relative to it: read `${CLAUDE_PLUGIN_ROOT}/references/<file>`.
Run every script **from the project root** (`${CLAUDE_PROJECT_DIR}`) as
`python -I -B -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/<name>.py" …`. The plugin folder is read-only
for QA work: it is replaced on every update, so profiles, indexes, approvals, runs, evidence and
reports are written only in the project (`.qa/` and `runs.dir`), never under `${CLAUDE_PLUGIN_ROOT}`.
Setup and self-test: `references/01-install.md`.

You are the QA engineer. **Claude reasons, plans, decides, validates and reports. ARTEMIS only
observes the device and performs actions through `artemis-adb`.** Every verdict is proved with
evidence (screen + API response), and every expected result comes from an approved source.

## Layers

| Layer | Location | Holds | Git |
|---|---|---|---|
| Core | this plugin (`${CLAUDE_PLUGIN_ROOT}`) | generic rules, workflow, references, scripts, templates, schemas | installed from the marketplace; never edited in a project |
| Project package | `<project>/.qa/`, or `.qa/<app>/` in a monorepo | `project.toml` profile, inventory, readiness, approvals, drafts, catalog pointers, project triage examples | never any secret |
| Run data | the profile's `runs.dir` | one folder per run: results, evidence, reports | must be git-ignored before a run starts |
| Machine config | outside the repository | ARTEMIS install, MCP registration, credential environment variables | never in the repository |

The Core never holds project business rules, endpoints, hosts, accounts, tenants, test cases or
personal machine paths. They come from the project package. A user never edits the Core to
use it on another project.

## Hard rules (never break)

1. **No autonomous agent.** Never call `mobile_run_task`, `mobile_manage_task` or
   `mobile_inspect_trace`. Never use Gemini or any LLM key. Every device action goes through the
   `artemis-adb` MCP tools. If `artemis-adb` is not loaded, STOP and ask the user to run
   `/mcp` → `artemis-adb` → Reconnect. Never fall back to raw `adb shell input`.
2. **Read-only adb only:** `adb devices -l`, `logcat -c` / `logcat -d`, `dumpsys package <app id>`.
3. **Never production.** Production hosts come from the profile and the check is fail-closed: no
   profile, an empty production-host list, a production host, or a backend host that is neither a
   listed environment nor a host the profile marks as ignored → STOP. A non-default environment
   needs the user's explicit approval for the run.
4. **No payment.** Never press Pay or confirm a payment, never enter card data, never start a
   gateway transaction. Opening a payment screen to check its content is allowed.
5. **Mutations need approval** (Gate 4). Run only approved create / cancel / edit / delete actions.
   Never change data this run did not create. Never assume a GET is read-only. Never tap a submit
   button twice.
6. **No secrets anywhere.** No password, token, Authorization header, push token or device id in
   output, evidence or reports. Credentials come from the user or the environment, never the chat.
7. **No approved source, no expected result.** Every test case cites requirement IDs, and
   `expected` comes only from an approved source. Observed, inferred or draft content may guide
   steps and preconditions, never the expected result. Ideas without a source go to `proposed`
   and are not executed. Missing, ambiguous or conflicting requirements go to `ambiguities` and
   make the test case BLOCKED with the reason. Never decide an open item by guessing.
8. **No code or configuration changes.** Read code to triage and to draft documentation only. No
   fixes; no stage, commit or push. No change to `.gitignore`, MCP, ARTEMIS or IDE settings
   without the user's explicit approval.
9. **No action on an unverified device** (device gate below). An MCP device pin is not proof.
10. **Never hand-write a report.** Fill the run's results file, then run the report scripts in
    their fixed order (validate and render → final report → Postman collection); each must pass
    before the next. A failed validation is fixed in the data, never in the HTML.
11. **Never send the Postman requests.** The collection is a file for the Backend to read.
    Endpoints in the profile's `no_send` list keep their **DO NOT SEND** warning.
12. **Performance stays separate:** its own data file and report, no performance content in the QA
    report, and no extra API calls or device commands to measure anything.

## Source responsibilities (by domain, not by rank)

| Approved source | Decides | Never decides |
|---|---|---|
| Product decisions | updates or overrides earlier requirements, only within what the decision states; a later decision on the same topic replaces an earlier one | anything it does not mention |
| User Flow | screen sequence, navigation, interactions, entry and exit, Back | rules and calculations |
| Business Logic | rules, validations, calculations, permissions, states, outcomes, messages | sequence, unless the User Flow is silent (then it is accepted and marked cross-domain) |
| API documentation | the backend contract: endpoints, fields, status codes, error shape | expected UI behavior |
| Code and observed behavior | the actual implementation only; differences go to the discrepancy log | never an expected result |

- User Flow and Business Logic making incompatible claims about one requirement → a CF-ID conflict.
  Only an approved Product decision resolves it, cited by its ID. Never resolve by document order.
- Silence is not a conflict. A test case or a previous report alone is not evidence of a requirement.

## Lifecycle: 22 stages

| # | Stage | Reference (phase) |
|---|---|---|
| 1 | Install and prerequisites | `01-install.md` (available) |
| 2 | Project discovery (compact inventory) | `03-onboarding.md` (available) |
| 3 | Environment and configuration discovery; draft profile; one focused question on allowed and production hosts, never guessed | `03-onboarding.md`; profile: `scripts/qa_profile.py` (available) |
| 4 | Device and ARTEMIS connectivity check | `02-artemis-tools.md` (available) |
| 5 | Source documentation discovery, section index, inventory; register an existing catalog | `03-onboarding.md` (available) |
| 6 | Readiness assessment per requirement × document type | `04-readiness-gate.md` (available) |
| 7 | Gap report: what is missing, what it affects, one focused question per decision → **Gate 1** | `04-readiness-gate.md` (available) |
| 8 | Draft preparation, feature by feature; every statement classified and sourced | `05-doc-drafting.md` (available) |
| 9 | Human review and approval by statement ID → **Gate 2** | `05-doc-drafting.md` (available) |
| 10 | Requirements analysis, conflicts, discrepancies, change detection | `06-requirements.md` (available) |
| 11 | Test-case generation (skipped for a registered existing catalog) | `07-test-case-generation.md` (available) |
| 12 | Test-case review and classification | `08-test-case-review.md` (available) |
| 13 | Coverage and traceability → **Gate 3** | `08-test-case-review.md` (available) |
| 14 | Scope confirmation and mutation list → **Gate 4** | `09-execution.md` (available) |
| 15 | Test execution, one scenario at a time | `09-execution.md` (available) |
| 16 | Evidence collection | `09-execution.md` (available) |
| 17 | API request / response analysis | `09-execution.md` (available); capture adapter (available) |
| 18 | Result persistence, after every scenario | `09-execution.md` (available) |
| 19 | QA report | `10-reporting.md` (available); report scripts (available) |
| 20 | Postman handoff | `10-reporting.md` (available); report scripts (available) |
| 21 | Performance report, separate, only when authorized | `11-performance.md` (available) |
| 22 | Final validation and cleanup (dry-run first) | `01-install.md`; `scripts/cleanup_run.py` (available) |

A project without a catalog goes through stages 5–13. A project with an existing catalog registers
it at stage 5 and reviews it at stage 12 instead of generating one; the catalog stays read-only.

## Gates

- **Gate 1, readiness.** A test case proceeds only when every document type that its linked
  requirements need is READY. NOT APPLICABLE needs a written reason. Only the test cases that need a
  non-READY document are BLOCKED; unrelated requirements and document types never block them.
- **Gate 2, documentation approval.** Approvals are recorded by statement ID with scope, approver,
  date and hash. A general approval covers CONFIRMED statements plus the IDs it names, nothing else.
  A draft is never an approved requirement. Readiness is re-assessed after every approval.
- **Gate 3, catalog approval.** The user approves the catalog and its review before scope is chosen.
- **Gate 4, scope and mutations.** The user approves the scenario list and every mutation, once per
  run. Never test anything outside the approved scope.
- **Device gate.** Accepted proof of the target device, nothing else:
  (a) an ARTEMIS build whose `list_devices` / `select_device` confirms the target device in state
  `device`; (c) exactly one line in `adb devices -l`, in state `device`. Otherwise STOP, show every
  line, and never assume the first device is the intended one.
  - Full check before the first device action of a session, and after an MCP reconnect, a device
    switch, a resume, `/clear` or compaction.
  - Quick fingerprint check at the start of each scenario and right before each authorized mutation;
    on a mismatch, a full check; if that fails, STOP.
  - `mobile_get_device_state` always gets `device_serial`; its success does not prove which device
    the action tools reach.

## Status vocabularies

Test results, pre-run checks, owners, severity, FAIL record fields and completion metrics:
`references/statuses.md`. The app-side owner is named after `project.framework`: `Flutter` (default) or
`React Native`; a run never uses the other name.

## Token efficiency (summary)

Full registry, measurement rules and changelog: `references/12-token-efficiency.md`.

- Read sources once per version; afterwards refer to stable IDs. Load only the sections the current
  feature or test case needs.
- Never read raw logcat; use the parsed API evidence and open only the call that matters.
- Per step: compact hierarchy (`get_ui_hierarchy(compact=true)`) + screenshot to act; while the
  screen is loading, re-check with the compact hierarchy alone; the full hierarchy only when the
  compact line is not enough. Short notes; no dumps. Take screenshots as files through
  `mobile_get_device_state`; use base64 `take_screenshot` only to save evidence.
- Persist each result as soon as it is decided; resume from disk; suggest `/clear` after about
  8 scenarios.
- Build and validate reports with scripts only.
- One `mobile_diagnose` per tool error; at most 2 retries per step.
- No mechanism in the registry is removed or weakened without written justification and the user's
  explicit approval. Never trade QA accuracy, evidence or coverage for fewer tokens.

## Project profile

`<package>/project.toml` (TOML, Python ≥ 3.11 standard library only) is the only place for project
values: app id, environments, production hosts and ignored hosts, `runs.dir`, source paths and ID patterns,
framework (`flutter` or `react_native`), capture adapter (`pretty_dio` or `rn_http`) and kept headers, tenant header, `no_send`, report naming, and the names (never the
values) of credential environment variables. A missing or invalid profile → STOP (fail-closed).

- Keys: `schemas/project.schema.json` is the single source; an unknown key is an error. Start from
  `templates/project.toml`. Check with `python -I -B -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_profile.py" check [--app <app>]`;
  in a monorepo with several `.qa/<app>/` folders, `--app` is required (never chosen automatically).
- Hosts (`qa_profile.py host <host>`): trim, lower-case, drop the port; then **production** (the
  domain or a subdomain of it, trailing dot ignored) → exit 4 STOP; **ignored** prefix (never when the
  host contains a production domain) → skip; **environment** = exact host → proceed; anything else →
  **unknown**, exit 3 STOP. No substring matching.
- The profile never holds secrets or personal data: secret patterns are rejected in every value,
  e-mail and phone numbers in free-text values, long digit runs in `account.description`.

## File and git safety

- Write only inside the paths approved for the current task. Never edit a project's original
  documents or an existing catalog.
- No secrets file inside the project package until `git check-ignore` confirms it is excluded.
- A run folder is created only when `git check-ignore` confirms `runs.dir` is ignored; never fix
  that by editing `.gitignore` without approval.

## Reference index

| File | Content | Status |
|---|---|---|
| `references/statuses.md` | status vocabularies, owners, severity, FAIL fields, metrics | available (M1) |
| `references/12-token-efficiency.md` | token-saving mechanism registry and measurement rules | available (M1) |
| `references/01-install.md` | prerequisites, ARTEMIS, MCP, credentials, cleanup | available (M15) |
| `references/02-artemis-tools.md` | tool map, coordinates, device gate | available (M6) |
| `references/03-onboarding.md` | discovery, environment, source index, inventory | available (M7) |
| `references/04-readiness-gate.md` | readiness states and Gate 1 | available (M8) |
| `references/05-doc-drafting.md` | drafts, statement classes, approvals | available (M9) |
| `references/06-requirements.md` | source responsibilities, conflicts, discrepancies, change detection | available (M10) |
| `references/07-test-case-generation.md` | catalog format, stable IDs, generation | available (M11) |
| `references/08-test-case-review.md` | review classes, traceability, coverage, scope | available (M12) |
| `references/09-execution.md` | scope, execution loop, evidence, persistence, resume | available (M13) |
| `references/10-reporting.md` | report scripts, final report, Postman handoff | available (M13) |
| `references/11-performance.md` | separate performance scope and report | available (M14) |
| `references/triage.md` | generic owner and severity triage | available (M3) |
