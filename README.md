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
| `CHANGELOG.md` | release notes |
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
