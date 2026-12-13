> **Superseded (2026-12-13):** this document comes from the former standalone `artemis-flutter-qa` repository.
> Install from the single `artemis-platform` marketplace instead: see `docs/INSTALL.md` at the
> repository root. Kept for history; the original text follows unchanged.

# ARTEMIS Flutter QA — Claude Code plugin marketplace

This repository is a Claude Code plugin marketplace with one plugin, **ARTEMIS Flutter QA**
(`artemis-flutter-qa`, version 1.0.0). It brings the `flutter-qa` skill: generic, rule-driven mobile
QA for Flutter apps on Android. **Claude is the test brain** (planning, decisions, validation,
reporting); **ARTEMIS is only the device layer** (screenshots, UI hierarchy, taps, swipes, text input
through its MCP servers). No LLM key or external LLM is used.

## Install

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa
claude plugin install artemis-flutter-qa@artemis-flutter-qa
```

Restart Claude Code, then invoke the skill explicitly in your project:

```
/artemis-flutter-qa:flutter-qa Onboard this project.
```

Installing the plugin does **not** install ARTEMIS, register its MCP servers or connect a device —
see `INSTALL.md`.

## What you need

| On your machine (once) | From your project |
|---|---|
| Claude Code with plugin marketplaces | a git repository; the run folder (e.g. `qa/`) git-ignored |
| Python 3.11+ (standard library only), Git | the Android application id |
| `adb` on PATH; one authorized device or emulator | every backend host classified by you: test environment, **production**, or ignored |
| ARTEMIS (team build) with its `artemis` and `artemis-adb` MCP servers registered | a **test** build that logs HTTP through PrettyDioLogger to logcat |
| read access to this repository (Git Credential Manager) | requirement documents (Business Logic, User Flow, decisions) whose statements have stable IDs |
| | a test-case catalog with stable IDs (or let Claude generate one), a person who approves requirement statements, a test account on the test environment (never typed into files or the chat) |

Details: `COLLEAGUE-QUICKSTART.md` sections A and C.1.

## What you get

All in your project — nothing is written into the plugin folder.

| Output | Where | For |
|---|---|---|
| Project profile, approvals, source index | `.qa/project.toml`, `.qa/approvals.md`, `.qa/index/` | onboarding, once per project |
| Readiness and coverage reports | `.qa/readiness/readiness-report.md`, `.qa/review/coverage-report.md` | which cases are READY / BLOCKED and why; requirements without cases |
| Run data | `<runs.dir>/run-YYYY-MM-DD-<env>/`: `scope.md`, `results.json`, `evidence/<TC-ID>/` (screenshots, redacted `api.json`) | the evidence behind every verdict |
| QA report | `report/summary.html` and one page per suite | QA |
| Final QA report | `<name_prefix>_Final_QA_Report_<ENV>_<date>.html` | the team: cycle blockers first, totals, coverage, every FAIL with owner, severity and evidence |
| Postman handoff | `Postman/<ENV>_Failed_Requests.postman_collection.json` + `README.md` | the backend team, to read — never sent |
| Performance report (only on request) | `perf/perf-report.html` | per call FAST / MEDIUM / SLOW / NOT MEASURED; separate from the QA report |

Verdicts: PASS, FAIL, BLOCKED, NEEDS MORE EVIDENCE, NOT TESTED, NOT APPLICABLE, NOT RUN — a case that
was not executed is never PASS. Exit codes of the scripts: `COLLEAGUE-QUICKSTART.md` section F.

## What it does

- Project onboarding: read-only discovery, a validated project profile (`.qa/project.toml`) with
  explicit test / production / ignored hosts.
- Documentation readiness: indexes your Business Logic, User Flow and decision documents by
  statement ID; expected results come only from approved statements.
- Test-catalog review and generation with traceability and coverage reports.
- Approved-scope execution on a real device: device gate, environment detection from captured API
  traffic (production stops the run), screen and API evidence per test case.
- Outputs: validated results, a final QA report (HTML), a Postman handoff of failed requests (never
  sent), a separate performance report on request, a usage report, and a safe cleanup.

All project data — profile, approvals, runs, evidence, reports — stays in **your** project
(`.qa/` and the git-ignored run folder). The plugin folder is read-only and replaced on update.

## Documents

| File | For |
|---|---|
| `INSTALL.md` | add the marketplace, install, verify, update, uninstall; ARTEMIS MCP, device, onboarding |
| `COLLEAGUE-QUICKSTART.md` | the full guide: prerequisites, onboarding, profile, sources, catalogs, execution, reports, troubleshooting |
| `COLLEAGUE-TRIAL.md` | a hands-on checklist from install to the first QA report |
| `docs/ARTEMIS-Flutter-QA-Colleague-Guide-AR.pdf` | Arabic guide for the team: what you need, the exact steps, the outputs you get |
| `CHANGELOG.md` | release notes |
| `MAINTAINING.md` | for the plugin maintainer: how to release a new version |
| `plugins/artemis-flutter-qa/README.md` | plugin layout and the self-test |
| `MANIFEST.sha256` | SHA-256 of every file in this repository (`sha256sum -c MANIFEST.sha256`) |

## Layout

```
.claude-plugin/marketplace.json        marketplace "artemis-flutter-qa" (one plugin)
plugins/artemis-flutter-qa/
  .claude-plugin/plugin.json           plugin manifest (name, version 1.0.0)
  skills/flutter-qa/SKILL.md           the skill (explicit invocation only)
  references/  scripts/  schemas/  templates/  tests/
```

## Status and limits

Version 1.0.0 is the packaging of the skill as delivered and self-tested on Windows 11 with
Python 3.13 (193 unit tests, golden diff of the report scripts). Not yet validated: a real device
end-to-end run from the installed plugin, a colleague's machine, macOS / Linux, Python 3.11 / 3.12.
Report any problem with the command, its full output and your environment.

Internal use only — see `LICENSE`.
