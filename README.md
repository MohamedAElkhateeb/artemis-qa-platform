# artemis-platform

One repository and one Claude Code marketplace for ARTEMIS at EXCP:

| Component | Path | What it is | Version | License |
|---|---|---|---|---|
| **ARTEMIS** (engine) | `components/artemis/` | Google ARTEMIS + company patches EXCP-0001..0003. The Android device observation and automation layer (MCP servers `artemis` and `artemis-adb`). **Not** a Claude Code plugin. | `excp-1.0.0` (tag `artemis-excp-1.0.0`) | Apache-2.0 (Google LLC), modified by EXCP |
| **artemis-setup** (plugin) | `plugins/artemis-setup/` | Installs a pinned ARTEMIS release from this repository into `%LOCALAPPDATA%\artemis-setup`, registers both MCP servers, verifies, updates, rolls back, uninstalls. | `1.0.0` | Proprietary (internal) |
| **artemis-flutter-qa** (plugin) | `plugins/artemis-flutter-qa/` | Flutter QA on Android: Claude is the test brain, ARTEMIS is the device layer. | `1.0.0` | Proprietary (internal) |

Marketplace: `.claude-plugin/marketplace.json` (name `artemis-platform`).

## For colleagues

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform
claude plugin install artemis-setup@artemis-platform
claude plugin install artemis-flutter-qa@artemis-platform
```

Restart Claude Code, then run `/artemis-setup:check`, `/artemis-setup:setup`, restart again,
and `/artemis-setup:verify`. No LLM / Gemini key is needed. Full guide: [docs/INSTALL.md](docs/INSTALL.md).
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
former standalone repositories (changelogs, maintenance notes, original guides). Where they
describe the old separate marketplaces, the documents above supersede them.
