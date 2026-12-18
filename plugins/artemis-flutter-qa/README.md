# artemis-flutter-qa (plugin)

ARTEMIS Flutter QA, version 1.1.0, for Flutter and React Native apps on Android. One skill, `flutter-qa`, invoked explicitly as
`/artemis-flutter-qa:flutter-qa` (`disable-model-invocation: true`: Claude never starts it on its
own). Claude is the test brain; ARTEMIS (`artemis` and `artemis-adb` MCP servers) is the device
layer. Standard-library Python 3.11+ only; no LLM key.

Install:

```
claude plugin marketplace add https://github.com/MohamedAElkhateeb/artemis-qa-platform
claude plugin install artemis-setup@artemis-platform
claude plugin install artemis-flutter-qa@artemis-platform
```

This plugin does not install ARTEMIS. The `artemis-setup` plugin from the same marketplace installs it
and registers both MCP servers: `/artemis-setup:setup`, then `/artemis-setup:verify`.

| Folder | Content |
|---|---|
| `skills/flutter-qa/SKILL.md` | stages, gates, hard rules, and where every rule lives |
| `references/` | the detailed rules, read on demand (`01-install.md` … ) |
| `scripts/` | deterministic tools: discovery, profile, index, readiness, catalog lint, trace, device gate, API capture, secret redaction, run, results, reports, Postman, performance, usage, cleanup |
| `schemas/` | JSON schemas: project profile, catalog, readiness, results, performance |
| `templates/` | project profile, approvals, catalog, draft and report templates, `mcp.json` |
| `react-native/` | the HTTP logger a React Native app adds to its debug build, and its setup steps |
| `tests/` | the self-test with a synthetic fixture project (example domains only) |

Paths: inside Claude Code the skill refers to this folder as `${CLAUDE_PLUGIN_ROOT}` and runs every
script from the **project root** as `python -I -B -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/<name>.py"`.
Nothing is ever written here: profiles, approvals, runs, evidence and reports go to the project.

Self-test (no device, no network):

```
python -I -B -X utf8 -m unittest discover -s "<installPath>/tests"
```

`<installPath>` comes from `claude plugin list --json`. Expected: `Ran 233 tests` and `OK`.

Documentation in the repository <https://github.com/MohamedAElkhateeb/artemis-qa-platform>:
installation `docs/INSTALL.md`; use (project onboarding, test execution, reports, troubleshooting)
sections C–F of `docs/artemis-flutter-qa/COLLEAGUE-QUICKSTART.md`; writing the requirement documents
`docs/WRITING-USER-FLOW-AND-BUSINESS-LOGIC.md`.

## License

MIT, Copyright (c) Mohamed A. Elkhateeb — see `LICENSE`. ARTEMIS, which this plugin drives through
its MCP servers, is a separate work under the Apache License 2.0.
