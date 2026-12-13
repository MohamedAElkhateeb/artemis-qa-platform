---
name: setup
description: Install the company ARTEMIS release pinned by this plugin into a private virtual environment under %LOCALAPPDATA%\artemis-setup, register the artemis and artemis-adb MCP servers at user scope, and verify them without a device or LLM key. Asks before replacing any registration it did not create.
disable-model-invocation: true
argument-hint: "[--replace-foreign]"
---

# /artemis-setup:setup — install and register ARTEMIS

Follow these steps in order. Stop at every approval point.

## 1. Check

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" check
```

(Use `py -3` if `python` is not found. If neither exists, stop and ask the user
to install a system Python 3.12 or 3.13.)

- If `prerequisites.missing` is not empty, **stop**. Explain each missing item
  and how to install it. Ask the user whether they want to install it
  themselves or want help. Never install Git, Python, uv or ADB without the
  user's explicit yes for that specific tool.
- If `pin_published` is false, stop. This plugin version points to a release
  that has not been published yet.

## 2. Plan

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" plan
```

Show the user:

- the install root;
- the release tag and commit;
- the Python that will be used;
- each step;
- the planned registration action for `artemis` and `artemis-adb`
  (`add` / `keep` / `replace-own` / `conflict`).

If any registration is `conflict`:

1. Show the current (redacted) entry.
2. Explain that the conflicting entry was not created by artemis-setup — for
   example an older manual ARTEMIS install such as one under `C:\Tools\artemis`.
3. Explain that replacing it backs it up so it can be restored with
   `/artemis-setup:uninstall` (restore option).
4. Ask: **"Replace the existing `<name>` MCP registration with the company
   release?"** Continue only with an explicit yes. Then pass `--replace-foreign`.

If the user said no, stop. Nothing has been changed.

## 3. Install

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" install [--replace-foreign]
```

This can take several minutes the first time (git clone plus locked dependency
install). It:

- clones the pinned tag of the artemis-platform monorepo;
- refuses to continue unless the commit SHA, the tree of `components/artemis` and the
  `uv.lock` SHA-256 all match the pin;
- builds `.venv` with `uv sync --locked`;
- runs the device-free smoke test;
- only then registers both servers.

If it fails, relay the `ERROR` text verbatim, then run `/artemis-setup:check`. A
failed install leaves the existing registrations unchanged.

## 4. Report

Relay the PASS / FAIL check list. Then tell the user:

- Restart Claude Code, or run `/mcp` → reconnect `artemis` and `artemis-adb`, so
  the new registrations load.
- No LLM / Gemini key is needed, and none should be added.
- Devices are never woken or unlocked automatically
  (`ARTEMIS_KEEP_DEVICE_AWAKE=false`). Unlock the phone yourself before device
  testing.
- Device testing is a separate step. Connect one authorized device and, in a
  new session, call `artemis-adb` `list_devices`.

## Never

- Never run `artemis mcp --install claude` (it overwrites `~/.claude/rules/artemis.md`).
- Never call `mobile_diagnose` with `attempt_fix`, `probe_device` or `launch_avd` during setup.
- Never call `mobile_run_task`.
- Never use `adb shell`.
- Never print `.env` contents, keys, tokens or Authorization headers.
