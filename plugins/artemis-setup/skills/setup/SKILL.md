---
name: setup
description: Install the custom ARTEMIS release pinned by this plugin into a private virtual environment under %LOCALAPPDATA%\artemis-setup, register the artemis and artemis-adb MCP servers at user scope, and verify them without a device or LLM key. With one yes from the user it also installs missing prerequisites (Python, uv, Git, platform-tools) with winget and puts adb on PATH. Asks before replacing any registration it did not create.
disable-model-invocation: true
argument-hint: "[--replace-foreign]"
---

# /artemis-setup:setup — install and register ARTEMIS

Follow these steps in order. Stop at every approval point.

Tell the user at the start: this is a one-time setup. It downloads ARTEMIS and its Python
libraries (the script prints the size), and at the end Claude Code needs **one** restart.

## 1. Check

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" check
```

Use `py -3` if `python` is not found or opens the Microsoft Store. If no Python runs at all:

1. Ask once: **"Python 3.13 is needed to set up ARTEMIS. Install it now with winget
   (`Python.Python.3.13`, for your user only; winget accepts its licence)?"**
2. Only with a yes: `winget install --id Python.Python.3.13 --exact --source winget --scope user
   --accept-package-agreements --accept-source-agreements --disable-interactivity --silent`.
3. Run the script with the new interpreter's full path, since this session's PATH is old:
   `%LOCALAPPDATA%\Programs\Python\Python313\python.exe` (in bash:
   `"$LOCALAPPDATA/Programs/Python/Python313/python.exe"`). No restart is needed for this.
   Use that same interpreter in place of `python` for every later command of this setup.

Then read `prerequisites`:

- `fixes` lists what is missing and how to fix it: `install` (with the `winget` id) or
  `add_to_path` (an adb that is installed, for example in the Android SDK, but not on PATH).
- If `fixes` is not empty, show it as one short list and ask **one** question, naming every
  item, for example: **"Install uv and Git with winget (winget accepts their licences) and add
  `C:\…\platform-tools` to your user PATH?"** The user may also pick some items. Never act on
  an item the user did not approve.
- With a yes, run `prepare` with exactly the approved items (comma-separated install list):

  ```bash
  python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" prepare --install uv,git --add-adb-to-path
  ```

  `prepare` prints the new `prerequisites`. Tools installed a moment ago are found in their
  install folders, so **continue with step 2 now; do not ask for a restart here.**
- If an item has `automatic: false` (no winget), give the user the manual step instead.
- If `prerequisites.missing` is still not empty after that, stop and say what is left.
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
4. Ask: **"Replace the existing `<name>` MCP registration with the custom
   release?"** Continue only with an explicit yes. Then pass `--replace-foreign`.

If the user said no, stop. Nothing has been changed.

## 3. Install

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/artemis_setup.py" install [--replace-foreign]
```

Run it **in the background** and keep the user informed: it prints one progress line per step
to stderr and to `<install_root>\install.log` (`install_root` comes from `check`). About
every 30 seconds read the last lines of that log and, when the step changed, tell the user in
one short line (for example "Step 3 of 4: installing 173 Python libraries, about 216 MB;
4 minutes so far"). The first install mostly waits on that download; later installs reuse uv's
cache. Do not start a second install while one is running. It:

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

- Restart Claude Code once, or run `/mcp` → reconnect `artemis` and `artemis-adb`, so
  the new registrations load. This is the only restart; PATH changes from `prepare` are
  picked up by the same restart.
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
