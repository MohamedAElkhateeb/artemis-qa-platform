# artemis-flutter-qa (plugin)

ARTEMIS Flutter QA, version 1.0.0. One skill, `flutter-qa`, invoked explicitly as
`/artemis-flutter-qa:flutter-qa` (`disable-model-invocation: true`: Claude never starts it on its
own). Claude is the test brain; ARTEMIS (`artemis` and `artemis-adb` MCP servers) is the device
layer. Standard-library Python 3.11+ only; no LLM key.

Install:

```
/plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa
/plugin install artemis-flutter-qa@artemis-flutter-qa
```

| Folder | Content |
|---|---|
| `skills/flutter-qa/SKILL.md` | stages, gates, hard rules, and where every rule lives |
| `references/` | the detailed rules, read on demand (`01-install.md` … ) |
| `scripts/` | deterministic tools: discovery, profile, index, readiness, catalog lint, trace, device gate, API capture, run, results, reports, Postman, performance, usage, cleanup |
| `schemas/` | JSON schemas: project profile, catalog, readiness, results, performance |
| `templates/` | project profile, approvals, catalog, draft and report templates, `mcp.json` |
| `tests/` | the self-test with a synthetic fixture project (example domains only) |

Paths: inside Claude Code the skill refers to this folder as `${CLAUDE_PLUGIN_ROOT}` and runs every
script from the **project root** as `python -I -B -X utf8 "${CLAUDE_PLUGIN_ROOT}/scripts/<name>.py"`.
Nothing is ever written here: profiles, approvals, runs, evidence and reports go to the project.

Self-test (no device, no network):

```
python -I -B -X utf8 -m unittest discover -s "<installPath>/tests"
```

`<installPath>` comes from `claude plugin list --json`. Expected: `Ran 193 tests` and `OK`.
Installation and use: `INSTALL.md` and `COLLEAGUE-QUICKSTART.md` in the repository root.
