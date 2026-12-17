# Architecture

```
artemis-qa-platform/
├── .claude-plugin/marketplace.json     one marketplace "artemis-platform" (2 plugins)
├── components/
│   └── artemis/                        ARTEMIS engine (Python, uv). NOT a Claude Code plugin.
│       ├── LICENSE, NOTICE-CUSTOM.md, third_party/mobile_use/{LICENSE,NOTICE}
│       ├── artemis_custom/             custom release info, patch docs, smoke test, gate
│       └── (upstream Google source + ARTEMIS-CUSTOM-0001..0003)
├── plugins/
│   ├── artemis-setup/                  plugin: install / register / verify / update / rollback / uninstall
│   │   ├── .claude-plugin/plugin.json, LICENSE (MIT)
│   │   ├── artemis-release.json        the pinned ARTEMIS release (see below)
│   │   ├── scripts/artemis_setup.py    standard-library engine
│   │   ├── skills/{check,setup,verify,update,rollback,uninstall}/
│   │   ├── tests/                      unit tests + isolated end-to-end test
│   │   └── docs/                       troubleshooting, E2E notes
│   └── artemis-flutter-qa/             plugin: Flutter QA (skill, references, scripts, schemas,
│                                       templates, tests, LICENSE (MIT))
├── docs/                               install guides, onboarding, checklist, architecture,
│   ├── artemis-setup/                  maintenance; the plugins' changelogs and the
│   └── artemis-flutter-qa/             Flutter QA usage guide
├── tools/check_monorepo.py             repository gate
├── README.md  CHANGELOG.md  LICENSE  LICENSES.md
```

## The three components

| | ARTEMIS | artemis-setup | artemis-flutter-qa |
|---|---|---|---|
| Kind | Python engine, two MCP stdio servers | Claude Code plugin | Claude Code plugin |
| Version source | `components/artemis/artemis_custom/release.json` (`excp-1.0.0`) | `plugins/artemis-setup/.claude-plugin/plugin.json` | `plugins/artemis-flutter-qa/.claude-plugin/plugin.json` |
| Release tag | `artemis-excp-<x.y.z>` | `artemis-setup-<x.y.z>` | `artemis-flutter-qa-<x.y.z>` |
| Tests | pytest in `components/artemis` | `python -m unittest discover -s plugins/artemis-setup/tests` + E2E | `python -m unittest discover -s plugins/artemis-flutter-qa/tests` |
| Changelog | `components/artemis/artemis_custom/CHANGELOG.md` | `docs/artemis-setup/CHANGELOG.md` | `docs/artemis-flutter-qa/CHANGELOG.md` |

Each component is versioned, tagged and tested on its own. A change under one component's path
must not change files of another; `tools/check_monorepo.py` reports which components a change
touches.

## Dependencies

```
artemis-flutter-qa ──uses MCP servers "artemis", "artemis-adb"──▶ registered by artemis-setup
artemis-setup ──clones tag artemis-excp-x.y.z, installs components/artemis──▶ ARTEMIS
```

- **QA → setup:** runtime only, through the MCP server *names* `artemis` and `artemis-adb` and the
  tools listed in `plugins/artemis-setup/artemis-release.json` (`required_tools`). The QA plugin
  does not import setup code and does not declare a plugin dependency; users install both.
  The QA plugin's `device_gate.py` can read the installed release: pass
  `--artemis-dir %LOCALAPPDATA%\artemis-setup\releases\<tag>-<sha12>\components\artemis`
  (or set `ARTEMIS_HOME` to it) to record the ARTEMIS commit in a QA run.
- **setup → ARTEMIS:** through the pin only. Setup never uses the copy of this repository that
  Claude Code cloned for the marketplace (it follows the branch and is not pinned).

## How setup installs ARTEMIS from this repository

`plugins/artemis-setup/artemis-release.json` pins:

| Field | Value (excp-1.0.0) | Checked how |
|---|---|---|
| `repository` | `https://github.com/MohamedAElkhateeb/artemis-qa-platform` | clone source (public, no sign-in) |
| `tag` | `artemis-excp-1.0.0` | `git clone --depth 1 --branch <tag>` (`core.autocrlf=false`) |
| `commit` | `89a1a1931d6eab0ee13d0bb33d1f1b3ecf1cdae2` | `HEAD` must equal it |
| `subdir` | `components/artemis` | ARTEMIS project inside the checkout |
| `subdir_tree` | `1a58a985d68a03d4a36f53f54d4875bca202e23a` | `git rev-parse HEAD:components/artemis` must equal it; it is also the tree of the ARTEMIS release merge commit `7549851b` |
| `uv_lock_sha256` | `2C63863D…C19A` | SHA-256 of `components/artemis/uv.lock` |

The pinned commit is the import commit of ARTEMIS; a plugin commit cannot pin itself, so the pin
always points at an earlier commit. The venv is built inside the checkout
(`components/artemis/.venv`, `uv sync --locked --no-dev`, system Python only), the servers are
registered at user scope with `PYTHONPATH=<…>\components\artemis`,
`ARTEMIS_KEEP_DEVICE_AWAKE=false`, `ARTEMIS_HELPER_AUTO_INSTALL=false`, and no LLM key.
Registrations the plugin did not create are never replaced without `--replace-foreign` (asked
for by the setup skill, backed up, restorable).
