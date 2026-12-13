> **Superseded (2026-12-13):** this document comes from the former standalone `artemis-setup` repository.
> Install from the single `artemis-platform` marketplace instead: see `docs/INSTALL.md` at the
> repository root. Kept for history; the original text follows unchanged.

# artemis-setup — Claude Code plugin marketplace

One plugin, **ARTEMIS Setup** (`artemis-setup@artemis-setup`). It installs the
company ARTEMIS release and registers it for Claude Code. That release is
Google ARTEMIS plus the EXCP patches, from the Azure repo `Common Project/artemis`.

- Colleagues: read [INSTALL.md](INSTALL.md).
- Maintainers: read [MAINTAINING.md](MAINTAINING.md).

| Command | Purpose |
|---|---|
| `/artemis-setup:check` | Read-only status: prerequisites, installed release, existing registrations |
| `/artemis-setup:setup` | Install the pinned release into a private venv, register `artemis` + `artemis-adb`, verify |
| `/artemis-setup:verify` | Device-free verification (MCP handshake + tool lists, no LLM key, `.env` isolation, safe startup) |
| `/artemis-setup:update` | Move to the release pinned by this plugin version; auto-rollback on failure |
| `/artemis-setup:rollback` | Back to the previous installed release |
| `/artemis-setup:uninstall` | Remove our registrations and releases; optionally restore replaced ones |

Design guarantees:

- **Pinned and verified.** The plugin installs one exact tag and commit, and
  checks that commit and the `uv.lock` SHA-256 before using it.
- **Isolated.** Each release gets its own `.venv` under
  `%LOCALAPPDATA%\artemis-setup`. Nothing is installed globally, and nothing goes
  into Program Files, the plugin cache, a Flutter project or a temp folder.
- **Polite to existing config.**
  - Registrations are created with `claude mcp add-json --scope user`.
  - Unrelated MCP servers are never touched.
  - A registration it did not create is replaced only after explicit approval,
    and it is backed up first.
- **Device-safe.**
  - Servers start with `ARTEMIS_KEEP_DEVICE_AWAKE=false`.
  - Setup and verify never run adb against a device, and never call
    `mobile_diagnose` repair, probe or emulator options.
- **No LLM.** No API key is needed, read or stored.
- **No duplicates.** The plugin does not declare its own MCP servers. Claude Code
  sees exactly one `artemis` and one `artemis-adb`, the user-scope registrations
  the QA plugin expects.

Platform: Windows only, tested on Windows 11 with Smart App Control on.
macOS and Linux are not supported yet.

Licence: the plugin is proprietary and for internal use (see [LICENSE](LICENSE)).
The ARTEMIS release it installs is Apache-2.0 (Google LLC) with EXCP
modifications. See `NOTICE-EXCP.md` in that repository.
