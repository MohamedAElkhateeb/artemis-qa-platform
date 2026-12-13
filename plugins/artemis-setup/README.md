# ARTEMIS Setup

ARTEMIS Setup installs the company ARTEMIS release (Google ARTEMIS plus EXCP
patches EXCP-0001 to EXCP-0003) into a private virtual environment under
`%LOCALAPPDATA%\artemis-setup`. It registers the `artemis` and `artemis-adb` MCP
servers for Claude Code at user scope, and verifies them without touching an
Android device or needing an LLM key.

Commands:

- `/artemis-setup:check`: read-only status;
- `/artemis-setup:setup`: install, register and verify;
- `/artemis-setup:verify`: device-free checks;
- `/artemis-setup:update`: move to the pinned release;
- `/artemis-setup:rollback`: return to the previous release;
- `/artemis-setup:uninstall`: remove the install.

Setup asks before it replaces any MCP registration it did not create, and never
installs Git, Python, uv or ADB without asking. Windows only.

Colleague guide: `INSTALL.md` at the repository root. Problems:
`docs/TROUBLESHOOTING.md`. Engine: `scripts/artemis_setup.py` (Python standard
library only).
