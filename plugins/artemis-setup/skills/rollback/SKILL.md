---
name: rollback
description: Switch the artemis and artemis-adb MCP registrations back to the previously installed company ARTEMIS release and verify it.
disable-model-invocation: true
---

# /artemis-setup:rollback — back to the previous release

1. Run `check`:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" check
   ```

   If `previous` is empty, say there is nothing to roll back to and stop.

2. Ask: **"Switch ARTEMIS from <current tag> back to <previous tag>?"** Continue
   only with an explicit yes.

3. Run:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" rollback
   ```

4. Relay the PASS / FAIL list, and tell the user to restart Claude Code or
   reconnect `artemis` and `artemis-adb` in `/mcp`.

After a rollback, `verify` reports `matches_plugin_pin: false`. That is expected.
`/artemis-setup:update` returns to the pinned release.
