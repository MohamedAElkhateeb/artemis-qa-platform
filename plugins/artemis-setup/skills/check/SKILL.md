---
name: check
description: Read-only check of the ARTEMIS installation for Claude Code — prerequisites (Windows, Git, uv, system Python 3.12/3.13, adb, Claude CLI, Smart App Control), the installed custom ARTEMIS release, and the current artemis / artemis-adb MCP registrations. Changes nothing. Use when the user asks whether ARTEMIS is installed or set up correctly, or before /artemis-setup:setup.
---

# /artemis-setup:check — read-only status

This command changes nothing. It never installs software, never edits MCP
registrations and never talks to an Android device.

1. Run:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" check
   ```

   If `python` is not found, try `py -3` with the same arguments. If neither
   exists, tell the user that a system Python 3.12 or 3.13 is needed (python.org
   or Microsoft Store) and stop. Do not install it yourself.

2. Summarise the JSON for the user in a short table:
   - **Prerequisites:** each tool found / missing, with its version. Relay every
     `missing` and `warnings` line verbatim. A tool in `not_on_path` is installed and usable
     by setup; list each entry of `fixes` (install with its winget id, or add to PATH).
   - **Smart App Control:** if it is `on`, say that a system Python (not
     uv-managed) is required. The plugin already handles this.
   - **Installed release:** tag, commit (first 12 characters), path, or "not installed".
   - **Plugin pin:** the release this plugin version installs. Say whether it is
     published (`pin_published`).
   - **Registrations:** for `artemis` and `artemis-adb`, whether each is
     present and whether it is ours (`ours: true` means created by artemis-setup).
     A registration that is present but not ours is a **conflict**. Show its
     command (already redacted), and say that `/artemis-setup:setup` will not
     replace it without the user's explicit approval.

3. Suggest the next step:
   - nothing installed and prerequisites ready → `/artemis-setup:setup`;
   - prerequisites missing → `/artemis-setup:setup`, which offers to install them with
     winget after the user's yes (this command installs nothing);
   - installed → `/artemis-setup:verify`.

Never print the contents of any `.env` file, API key, token or Authorization
header. Never ask the user for an LLM key — none is needed.
