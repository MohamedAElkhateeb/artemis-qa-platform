---
name: update
description: Install the ARTEMIS release pinned by the current artemis-setup plugin version next to the installed one, switch the MCP registrations to it, verify, and roll back automatically if verification fails.
disable-model-invocation: true
---

# /artemis-setup:update — move to the pinned release

1. Run `check` and compare `installed.commit` with `plugin_pin.commit`:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" check
   ```

   If they are equal, say "Already on <tag>" and stop. To get a newer pin, the
   user first updates the plugin itself:

   ```
   claude plugin marketplace update artemis-platform
   claude plugin update artemis-setup@artemis-platform
   ```

2. Show the user the change: the installed tag and commit → the pinned tag and
   commit. Ask: **"Update ARTEMIS from <old tag> to <new tag>?"** Continue only
   with an explicit yes.

3. Run:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" update
   ```

   The old release stays on disk. If verification of the new release fails, the
   script switches the registrations back to the old release (`rolled_back: true`).
   It writes progress to `<install_root>\install.log`, like `/artemis-setup:setup`; run it in
   the background and relay a short line when the step changes.

4. Relay the PASS / FAIL list. Tell the user to restart Claude Code or reconnect
   `artemis` and `artemis-adb` in `/mcp`.

Registrations not created by artemis-setup are never replaced here. If one
appears, follow the conflict procedure in `/artemis-setup:setup`.
