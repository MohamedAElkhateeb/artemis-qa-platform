---
name: uninstall
description: Remove the artemis and artemis-adb MCP registrations created by artemis-setup and delete the installed ARTEMIS releases; optionally restore registrations it replaced and delete the ARTEMIS data directory.
disable-model-invocation: true
argument-hint: "[--restore-foreign] [--purge-data]"
---

# /artemis-setup:uninstall — remove the company ARTEMIS install

1. Run `check` and show the user what will happen:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" check
   ```

   - registrations with `ours: true` will be removed. Others are left untouched;
   - `%LOCALAPPDATA%\artemis-setup\releases` will be deleted;
   - the ARTEMIS data directory (`...\artemis-setup\data`: traces, screenshots)
     is kept unless the user asks to purge it;
   - if artemis-setup replaced someone else's registration earlier, it can be
     restored.

2. Ask: **"Uninstall the company ARTEMIS release and remove its MCP
   registrations?"**
   - If artemis-setup replaced a registration earlier, also ask: **"Restore the
     previous `<name>` registration?"**
   - Also ask: **"Delete the ARTEMIS data directory (traces and screenshots)?"**

   Continue only with explicit answers.

3. Run with the flags the user approved:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" uninstall [--restore-foreign] [--purge-data]
   ```

4. Report what was removed, restored, left untouched and kept. Tell the user to
   restart Claude Code. The plugin itself is removed separately:

   ```
   claude plugin uninstall artemis-setup@artemis-platform
   ```
