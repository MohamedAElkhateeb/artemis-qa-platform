# ARTEMIS Setup

ARTEMIS Setup is a Claude Code plugin that installs the custom ARTEMIS release (Google ARTEMIS
plus the custom ARTEMIS patches ARTEMIS-CUSTOM-0001 to ARTEMIS-CUSTOM-0003) into a private
virtual environment under `%LOCALAPPDATA%\artemis-setup`. It registers the `artemis` and
`artemis-adb` MCP servers for Claude Code at user scope, and verifies them without touching an
Android device or needing an LLM key.

Version 1.0.2. Windows 10/11 only.

## Commands

- `/artemis-setup:check`: read-only status (prerequisites, pinned release, current install);
- `/artemis-setup:setup`: install, register and verify;
- `/artemis-setup:verify`: device-free checks (release commit, source tree, `uv.lock` hash, venv,
  both MCP servers, `.env` isolation);
- `/artemis-setup:update`: move to the pinned release;
- `/artemis-setup:rollback`: return to the previous release;
- `/artemis-setup:uninstall`: remove the install.

Setup asks before it replaces any MCP registration it did not create, and never installs Git,
Python, uv or ADB without asking.

## What it installs

ARTEMIS comes from `components/artemis` of the public repository
<https://github.com/MohamedAElkhateeb/artemis-qa-platform>, at the tag pinned in
`artemis-release.json` (`artemis-custom-1.0.1`). Before installing, setup checks that the tag
resolves to the pinned commit, that the ARTEMIS source tree matches the pinned tree, and that
`uv.lock` matches the pinned SHA-256. No account, token or sign-in is needed.

## Requirements

Windows 10/11, the Claude Code CLI (`claude`), Git, uv, and a system CPython 3.13 or 3.12
(python.org or Microsoft Store). `adb` (Android platform-tools) is needed only for device testing.
No Gemini or other LLM key is needed.

## Install

```
claude plugin marketplace add https://github.com/MohamedAElkhateeb/artemis-qa-platform
claude plugin install artemis-setup@artemis-platform
```

Restart Claude Code, then run `/artemis-setup:check`, `/artemis-setup:setup`, restart again, and
`/artemis-setup:verify`.

Full guide: `docs/INSTALL.md` at the repository root. Problems: `docs/TROUBLESHOOTING.md`.
Engine: `scripts/artemis_setup.py` (Python standard library only). Self-test:
`python -I -B -X utf8 -m unittest discover -s tests` in this folder.

## License

MIT, Copyright (c) Mohamed A. Elkhateeb — see `LICENSE`. The ARTEMIS software that this plugin
installs is a separate work under the Apache License 2.0 (Google LLC, with custom modifications by
Mohamed A. Elkhateeb); the MIT License of this plugin does not apply to it.
