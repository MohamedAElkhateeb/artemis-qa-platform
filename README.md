# artemis-platform

One repository and one Claude Code marketplace for ARTEMIS at EXCP:

| Component | Path | What it is | Version (releases) | License |
|---|---|---|---|---|
| **ARTEMIS** (engine) | `components/artemis/` | Google ARTEMIS + company patches EXCP-0001..0003. The Android device observation and automation layer (MCP servers `artemis` and `artemis-adb`). **Not** a Claude Code plugin. | `excp-1.0.0` (tag `artemis-excp-1.0.0`) | Apache-2.0 (Google LLC), modified by EXCP |
| **artemis-setup** (plugin) | `plugins/artemis-setup/` | Installs a pinned ARTEMIS release from this repository into `%LOCALAPPDATA%\artemis-setup`, registers both MCP servers, verifies, updates, rolls back, uninstalls. | `version` in its `plugin.json` (tags `artemis-setup-<version>`) | Proprietary (internal) |
| **artemis-flutter-qa** (plugin) | `plugins/artemis-flutter-qa/` | Flutter QA on Android: Claude is the test brain, ARTEMIS is the device layer. | `version` in its `plugin.json` (tags `artemis-flutter-qa-<version>`) | Proprietary (internal) |

Marketplace: `.claude-plugin/marketplace.json` (name `artemis-platform`).

## For colleagues

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform
claude plugin install artemis-setup@artemis-platform
claude plugin install artemis-flutter-qa@artemis-platform
```

Restart Claude Code, then run `/artemis-setup:check`, `/artemis-setup:setup`, restart again,
and `/artemis-setup:verify`. No LLM / Gemini key is needed. Full guide: [docs/INSTALL.md](docs/INSTALL.md)
(Arabic: [docs/INSTALL.ar.md](docs/INSTALL.ar.md)). The `claude …` commands need the Claude Code
CLI in a terminal, also if you use Claude Desktop.
Using Flutter QA on a project: [docs/INSTALL.md](docs/INSTALL.md) section 7, then sections C–F of
[docs/artemis-flutter-qa/COLLEAGUE-QUICKSTART.md](docs/artemis-flutter-qa/COLLEAGUE-QUICKSTART.md).
Acceptance checklist: [docs/COLLEAGUE-ACCEPTANCE-CHECKLIST.md](docs/COLLEAGUE-ACCEPTANCE-CHECKLIST.md).

## For maintainers

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): components, how setup installs ARTEMIS, dependencies.
- [docs/MAINTAINING.md](docs/MAINTAINING.md): per-component tests and release procedures,
  upstream (Google) sync.
- [docs/VALIDATION-REPORT.md](docs/VALIDATION-REPORT.md): what was tested, and what was not run.
- [docs/MIGRATION.md](docs/MIGRATION.md): how the three former repositories were merged, with the
  commit mapping.
- [LICENSES.md](LICENSES.md): which license applies where.
- `tools/check_monorepo.py`: repository gate (forbidden files, secrets, personal paths, licenses,
  marketplace, release pin).

`docs/artemis-setup/` and `docs/artemis-flutter-qa/` hold the repository-level documents of the
former standalone repositories, which were merged here and deleted on 2026-12-13 (changelogs,
maintenance notes, original guides). The component changelogs there are current. Where the other
documents describe the old separate marketplaces or repositories, the documents above supersede
them.
