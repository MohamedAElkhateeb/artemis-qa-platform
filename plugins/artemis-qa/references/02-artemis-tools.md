# ARTEMIS tools and the device gate

rules-version: 1

Claude is the test brain (reasoning, planning, decisions, validation, reporting). ARTEMIS is only the
device layer: screenshots, UI hierarchy, taps, swipes, text input. Nothing here needs an LLM key.

## 1. Hard rules

- Never call `mobile_run_task`, `mobile_manage_task` or `mobile_inspect_trace`. Never start the
  ARTEMIS autonomous agent; never ask for, configure or expose an LLM API key.
- Every device action goes through the `artemis-adb` MCP tools. Never use raw `adb shell input`
  (tap, swipe, text, keyevent) or a shell script to drive the app.
- If the `artemis-adb` tools are not loaded, STOP and ask the user to run `/mcp` → `artemis-adb` →
  Reconnect (or restart Claude Code). Never fall back to raw adb or to `mobile_run_task`.
- Read-only adb only: `adb devices -l`, `logcat -c`, `logcat -d`, `dumpsys package <app id>`, and
  `adb pull` of logs. The scripts use no other adb command.
- One interaction tool against a device at a time.

## 2. Tool map

| Purpose | Tool | Notes |
|---|---|---|
| Observe | `mobile_get_device_state` (`view_type` `screenshot` or `hierarchy`) | always pass `device_serial` = the verified device; the screenshot is a file path to Read; hierarchy bounds are **normalized 0–1000** |
| Act | `artemis-adb`: `tap`, `long_press_on`, `swipe`, `back`, `press_key`, `focus_and_input_text`, `focus_and_clear_text`, `erase_one_char`, `launch_app`, `stop_app`, `open_link` | coordinates in **pixels** |
| Act-side hierarchy | `artemis-adb get_ui_hierarchy(compact=true)` | one line per element: pixel bounds, text, `desc`, `hint`, `id`, flags (`clickable`, `disabled`, `checked`, `password`, …) and its index in the full list |
| Evidence image | `artemis-adb take_screenshot` | base64 and expensive: only to save evidence |
| Devices | `artemis-adb list_devices`, `select_device` | when the installed ARTEMIS has them (method (a)) |
| Diagnose | `mobile_diagnose` | no LLM; see section 5 |

Coordinates: take tap targets from `get_ui_hierarchy` (pixels, no conversion): tap the centre of the
bounds. From `mobile_get_device_state(hierarchy)`: `x_px = x / 1000 × width`, `y_px = y / 1000 × height`.

Compact or full hierarchy:

- Use `get_ui_hierarchy(compact=true)` for every observation. Its lines keep every element that has
  text, content-desc, hint, resource-id or a flag; only empty layout containers are left out.
- Call `get_ui_hierarchy()` without `compact` (the full JSON) only when the compact line is not
  enough: an attribute it leaves out, or text cut at 300 characters (marked `see the full list`).
  Find the element by the index the compact line shows.
- An ARTEMIS older than custom-1.1.0 ignores `compact` and returns the full JSON: use it as it is.

## 3. Device gate (no action on an unverified device)

Input: every line of `adb devices -l`, in every state (`device`, `unauthorized`, `offline`,
`no permissions`, `recovery`, `sideload`, anything else). `scripts/device_gate.py` reads it read-only.
An ARTEMIS build without device selection uses the first device it lists without saying so, so any
extra line, in any state, counts as ambiguity.

Accepted proof (one must pass, otherwise **STOP**):

| Method | Condition | Command |
|---|---|---|
| **(a)** ARTEMIS with `list_devices` / `select_device` | the tools confirm the selected device = the target, in state `device` (Claude checks their output), and adb shows that serial in state `device` | `device_gate.py full --method a --serial S --artemis-confirmed --qa-dir D` |
| **(c)** any ARTEMIS | exactly **one** line in the whole `adb devices -l` output, in state `device` | `device_gate.py full --method c --qa-dir D` |

- An MCP device pin (`ARTEMIS_DEVICE_ID` / `ADB_DEVICE_SERIAL` in the MCP configuration) is **not
  proof**: the effective environment of the MCP server is not visible. It may be documented as a
  setting, never used as the gate.
- **STOP** shows every line and asks the user to choose a device (method (a)) or to disconnect the
  extra devices (method (c)). Never assume the first device is the intended one.
- `mobile_get_device_state` always gets `device_serial` = the verified device. Its success does **not**
  prove which device the action tools reach.
- Before the first action after any verification, compare `artemis-adb get_ui_hierarchy(compact=true)`
  with `mobile_get_device_state(hierarchy, device_serial)`: screen size, package, visible texts (the
  compact header gives the screen size and the packages). A
  difference → STOP. A match is supporting evidence only; the proof is (a) or (c).
- Record: `<QA_DIR>/device_state.json` (written by `full`): serial, model, method, fingerprint (hash of
  all `adb devices -l` lines), time, ARTEMIS commit and whether its working tree is modified, and the
  `adbutils` version (from `--artemis-dir` or `ARTEMIS_HOME`, read-only; otherwise UNKNOWN). It is a
  separate file, so the results file shape does not change. `init_run.py create` moves it from
  `<runs.dir>/_staging` into the new run folder.
- `ANDROID_SERIAL` (and `ARTEMIS_DEVICE_ID` for the scripts) must equal the verified device;
  `collect_api_log.py` and `device_gate.py` refuse to run otherwise.
- A project-root `.env` naming `ARTEMIS_DEVICE_ID` or `ADB_DEVICE_SERIAL` is reported by key name
  only; tell the user, since it can pin ARTEMIS to another device.

**The verification is void after:** an MCP reconnect; a resume, `/clear` or compaction; the user saying
the device changed; a tool error that mentions the device or the connection; a fingerprint change; a
change to the ARTEMIS configuration.

**Full check** (`full`): before the first action of a session, and after any of the events above.
**Quick check** (`device_gate.py quick --qa-dir D`, one line): at the start of every scenario and right
before every authorized mutation. If it fails → full check; if that fails → STOP.

## 4. Per-step loop

1. Observe: screenshot + compact hierarchy. 2. Identify the screen and its controls. 3. Decide the
next action from the approved test case. 4. Act through `artemis-adb`. 5. Let the UI settle, then
observe again; while it is still loading (a spinner, a progress bar, the expected element not there
yet), re-check with the compact hierarchy alone and take the screenshot once it has settled.
6. Compare with the expected result and record the status with evidence.

- Never assume an action worked because the tool returned success: check the resulting screen.
- Judge from the screenshot what only the screen shows: images, colours, layout, overlap, and text the
  app draws without an accessibility label (common in Flutter). Text missing from the hierarchy is not
  proof that it is missing from the screen.
- Save evidence screenshots for important transitions and for every failure.
- Never tap a submit or payment button twice. Never press Pay, enter card data or confirm a payment.

## 5. Diagnosis

- Whenever an ARTEMIS tool errors, no device is found, or ARTEMIS "does not work": `mobile_diagnose`
  first, before asking the user to run adb commands. At most one diagnosis per tool error and two
  retries per step.
- `mobile_diagnose(attempt_fix=true)` lets ARTEMIS fix itself (ADB keys, ADB server restart when safe,
  stale locks, accessibility helper) before any manual step. `probe_device=true` runs a full
  screenshot + hierarchy check.
- Follow `next_steps` in order: `Run:` lines are single local, non-destructive commands; `Guidance:`
  lines go to the user verbatim. Ask before installing software.
- Ignore LLM-credential findings (they only concern `mobile_run_task`). `ready` or `degraded` is
  enough; relay `[OPTIONAL]` steps once and do not loop on them.
- A device held by an active or queued task is not touched; ask the user.
- Emulators: `mobile_diagnose(launch_avd="<name>")`, then diagnose again after about a minute. Never
  start an emulator from the shell.
- After changing ARTEMIS or MCP configuration, reload the servers (`/mcp`) before using the tools.

## 6. Known upstream limit (UPSTREAM-1)

The ARTEMIS action tools do not return the serial of the device they acted on, and there is no
`current_device` tool. Requested upstream: return the target serial in every action result, or add a
`current_device` tool. Until then, an MCP pin cannot be verified and is not accepted as proof.

## Changelog

| rules-version | Date | Change | Kind |
|---|---|---|---|
| 1 | 2026-12-10 | Initial version (M6): tool map, device gate (methods (a) and (c) only), invalidation, quick check, diagnosis, UPSTREAM-1. | semantic |
