# artemis-qa-platform

ARTEMIS for Claude Code: Android device observation and automation over MCP, and a rule-driven
QA workflow for Flutter and React Native apps on top of it. Claude is the test brain (planning, decisions, verification,
reports); ARTEMIS is the device layer (screenshots, UI hierarchy, taps, swipes, text input).

Maintained by Mohamed A. Elkhateeb — <https://github.com/MohamedAElkhateeb/artemis-qa-platform>.

[![ARTEMIS QA one-minute demo](docs/assets/artemis-qa-demo.gif)](docs/assets/artemis-qa-demo.mp4)

*One-minute demo, no sound; the on-screen text is in Egyptian Arabic. Click it for the MP4.*

| Component | Path | What it is | Version | License |
|---|---|---|---|---|
| **ARTEMIS** (engine) | `components/artemis/` | Google ARTEMIS + custom ARTEMIS patches ARTEMIS-CUSTOM-0001..0004. Two MCP servers: `artemis` (device state, diagnostics) and `artemis-adb` (taps, swipes, text, keys, apps, UI hierarchy, screenshots, device selection). **Not** a Claude Code plugin. | `custom-1.1.0` (tag `artemis-custom-1.1.0`) | Apache-2.0 (Google LLC), modified by Mohamed A. Elkhateeb |
| **artemis-setup** (plugin) | `plugins/artemis-setup/` | Installs the pinned ARTEMIS release from this repository into `%LOCALAPPDATA%\artemis-setup`, registers both MCP servers, verifies, updates, rolls back, uninstalls. | `version` in its `plugin.json` | MIT |
| **artemis-qa** (plugin) | `plugins/artemis-qa/` | Flutter and React Native QA on Android: project onboarding, requirement readiness, test-case catalog and traceability, execution with screen and API evidence, QA report, Postman handoff, optional performance report. | `version` in its `plugin.json` | MIT |

Marketplace: `.claude-plugin/marketplace.json` (name `artemis-platform`).

## Custom ARTEMIS patches

| Patch | What it changes |
|---|---|
| ARTEMIS-CUSTOM-0001 | Every `artemis-adb` command re-discovers the connected devices: one device is used automatically, several require an explicit `select_device`, and a phone can be swapped without reconnecting MCP. |
| ARTEMIS-CUSTOM-0002 | No LLM key is needed for device observation and the ADB tools; a missing key is "optional", not "blocked". |
| ARTEMIS-CUSTOM-0003 | ARTEMIS never loads the `.env` of the project it is started from, so an app's API keys never reach it. |
| ARTEMIS-CUSTOM-0004 | `get_ui_hierarchy(compact=True)` returns one short line per useful element instead of the full JSON, so each step costs far fewer tokens. |

Details: `components/artemis/artemis_custom/patches/`.

## Requirements

- Windows 10 or 11 (the setup plugin is Windows-only; macOS and Linux are not supported yet);
- the Claude Code CLI (`claude`), also if you use Claude Desktop;
- Git, uv, and a **system** CPython 3.13 or 3.12 (python.org or Microsoft Store);
- Android platform-tools (`adb`) on `PATH` and an Android phone or emulator, for device testing.

No Gemini or other LLM key is needed. (Upstream ARTEMIS also has an autonomous agent mode,
`mobile_run_task`, which needs an LLM provider; these plugins never use it.)

## Install

```
claude plugin marketplace add https://github.com/MohamedAElkhateeb/artemis-qa-platform
claude plugin install artemis-setup@artemis-platform
claude plugin install artemis-qa@artemis-platform
```

Restart Claude Code, then inside Claude Code run `/artemis-setup:check`, `/artemis-setup:setup`,
restart again, and `/artemis-setup:verify`. In a Flutter project, run
`/artemis-qa:mobile-qa` to onboard the project and run QA.

## Documentation

- [docs/INSTALL.md](docs/INSTALL.md) — full installation, phone connection, first QA run,
  updates, uninstall and troubleshooting (Arabic: [docs/INSTALL.ar.md](docs/INSTALL.ar.md)).
- [docs/ONBOARDING.md](docs/ONBOARDING.md) — onboarding guide in English and Egyptian Arabic.
- [docs/artemis-qa/COLLEAGUE-QUICKSTART.md](docs/artemis-qa/COLLEAGUE-QUICKSTART.md),
  sections C–F — the QA usage guide (Flutter and React Native): onboarding, execution, reports, troubleshooting.
- [docs/WRITING-USER-FLOW-AND-BUSINESS-LOGIC.md](docs/WRITING-USER-FLOW-AND-BUSINESS-LOGIC.md) —
  how to write the requirement documents the QA plugin tests against
  ([Arabic](docs/WRITING-USER-FLOW-AND-BUSINESS-LOGIC.ar.md)).
- [docs/COLLEAGUE-ACCEPTANCE-CHECKLIST.md](docs/COLLEAGUE-ACCEPTANCE-CHECKLIST.md) — hands-on
  acceptance checklist for a new machine.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — components, how setup installs ARTEMIS,
  dependencies.
- [docs/MAINTAINING.md](docs/MAINTAINING.md) — tests and release procedures per component, upstream
  (Google) sync.
- [components/artemis/artemis_custom/README.md](components/artemis/artemis_custom/README.md) — the
  custom ARTEMIS distribution: MCP servers, developer workflow, gates.
- `tools/check_monorepo.py` — repository gate (forbidden files, secrets, personal paths, licenses,
  marketplace, release pin).

Changelogs: [CHANGELOG.md](CHANGELOG.md) (repository),
[components/artemis/artemis_custom/CHANGELOG.md](components/artemis/artemis_custom/CHANGELOG.md),
[docs/artemis-setup/CHANGELOG.md](docs/artemis-setup/CHANGELOG.md),
[docs/artemis-qa/CHANGELOG.md](docs/artemis-qa/CHANGELOG.md).

## License and attribution

- The plugins, tooling and documentation are MIT licensed, Copyright (c) Mohamed A. Elkhateeb
  ([LICENSE](LICENSE), and a copy in each plugin).
- ARTEMIS (`components/artemis/`) is by Google LLC under the Apache License 2.0
  ([components/artemis/LICENSE](components/artemis/LICENSE)); the custom changes are by
  Mohamed A. Elkhateeb under the same license
  ([components/artemis/NOTICE-CUSTOM.md](components/artemis/NOTICE-CUSTOM.md)).
- `components/artemis/third_party/mobile_use/` is by Minitap under the Apache License 2.0.

Full map: [LICENSES.md](LICENSES.md).
