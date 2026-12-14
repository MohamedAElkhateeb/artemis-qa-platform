---
name: verify
description: Device-free verification of the installed company ARTEMIS release — release commit, ARTEMIS source tree and uv.lock hash, venv start, both MCP registrations (command, args, safe env, no keys), and an MCP initialize + tools/list smoke test of both servers with no LLM key, from a fake Flutter project whose .env must not be loaded. Never touches a device.
argument-hint: "[--no-smoke]"
---

# /artemis-setup:verify — device-free verification

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" --json verify
```

`--json` is a global option and must come **before** `verify`. If the user passed
`--no-smoke`, add it after `verify`. (Use `py -3` if `python` is not found.)

Report every check as PASS or FAIL. Use a table, failed checks first. The checks
cover:

- the release recorded and present on disk;
- the venv Python starts. A failure here mentioning os error 4551 means Smart App
  Control blocked it; see the plugin's TROUBLESHOOTING;
- the release commit, an unmodified tree, and the `components/artemis` source tree
  matching the pin;
- the `uv.lock` hash;
- `artemis` and `artemis-adb` registrations: present, identical to what the
  release expects, `ARTEMIS_KEEP_DEVICE_AWAKE=false`, no API keys in their env;
- the smoke test:
  - `env-isolation`: a Flutter project's `.env` is not loaded, no LLM key, the
    keep-awake service is disabled;
  - `mcp:artemis` and `mcp:artemis-adb`: the MCP handshake works and every
    required tool is listed.

Also report `matches_plugin_pin`. If false, the installed release differs from
this plugin version's pin, for example after a rollback. That is information,
not a failure. `/artemis-setup:update` installs the pinned one.

Overall result: PASS only if every check passed.

On FAIL, suggest the matching fix:

- re-run `/artemis-setup:setup`;
- or `/artemis-setup:update`;
- or follow `docs/TROUBLESHOOTING.md` in this plugin.

Do not try workarounds such as raw adb, editing `~/.claude.json` by hand, or
`artemis mcp --install`.

This command never wakes, unlocks or touches a device, and needs no LLM key.
