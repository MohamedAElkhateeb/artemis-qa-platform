# ARTEMIS — Custom ARTEMIS distribution

This is Google's ARTEMIS (Apache-2.0) with three small custom ARTEMIS patches. Claude Code
uses it as its **Android device observation and automation layer**. Claude is the
test brain; ARTEMIS only takes screenshots, reads the UI hierarchy and sends
taps, swipes and text. No LLM key is needed, and none is used.

Users do **not** clone this directory by hand. The `artemis-setup` Claude Code
plugin installs a pinned release of it and registers the MCP servers. See
`docs/INSTALL.md` at the repository root.

## What is different from upstream

| Patch | Why | Doc |
|---|---|---|
| ARTEMIS-CUSTOM-0001 | Commands always reach the right device; a phone can be unplugged or swapped without reconnecting MCP; several devices → explicit choice | [patches/ARTEMIS-CUSTOM-0001](patches/ARTEMIS-CUSTOM-0001-dynamic-device-selection.md) |
| ARTEMIS-CUSTOM-0002 | No LLM key needed: a missing key is "optional", not "blocked" | [patches/ARTEMIS-CUSTOM-0002](patches/ARTEMIS-CUSTOM-0002-optional-llm-credentials.md) |
| ARTEMIS-CUSTOM-0003 | A Flutter project's `.env` (its API keys) is never loaded into ARTEMIS | [patches/ARTEMIS-CUSTOM-0003](patches/ARTEMIS-CUSTOM-0003-env-isolation.md) |

Everything else is upstream, unchanged. The upstream base commit is in
[`release.json`](release.json).

## MCP servers

The setup plugin registers them at user scope:

| Name | Command | Tools the plugins use |
|---|---|---|
| `artemis` | `<venv>\Scripts\python.exe -m mcp_server` | `mobile_get_device_state`, `mobile_diagnose` (never `mobile_run_task`) |
| `artemis-adb` | `<venv>\Scripts\python.exe -m artemis.mcp.adb_server` | `tap`, `swipe`, `long_press_on`, `back`, `launch_app`, `stop_app`, `open_link`, `focus_and_input_text`, `focus_and_clear_text`, `erase_one_char`, `press_key`, `get_ui_hierarchy`, `take_screenshot`, `list_devices`, `select_device` |

Registration environment:

```
PYTHONUNBUFFERED=1
PYTHONPATH=<release dir>
ARTEMIS_APP_DIR=<install root>\data
ARTEMIS_KEEP_DEVICE_AWAKE=false
ARTEMIS_HELPER_AUTO_INSTALL=false
```

`ARTEMIS_KEEP_DEVICE_AWAKE=false` turns off upstream's keep-awake service. When it
is on, that service runs `svc power stayon usb`, `KEYCODE_WAKEUP` and
`wm dismiss-keyguard` on every attached device. The rule in this distribution is that a
device is never woken, unlocked or reconfigured automatically.

## Developer workflow

Requirements:

- Windows 10/11;
- Git;
- `uv` ≥ 0.9;
- a **system** CPython 3.12 or 3.13 (python.org or Microsoft Store).

On machines with Windows Smart App Control enabled, the virtual-environment
`python.exe` created from a uv-*managed* Python is blocked (os error 4551). Use a
system Python:

```powershell
$env:UV_PYTHON_PREFERENCE = "only-system"
uv sync --dev --locked --python 3.13
```

Device-free gates. These are the same as upstream CI plus the custom checks:

```powershell
$env:PYTHONUTF8 = "1"
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked python scripts/quality_ratchet.py
.venv\Scripts\python.exe -m pyright --project pyright-core.json
# upstream agent tests construct a Gemini client: any dummy value works, no network is used
$env:GEMINI_API_KEY = "excp-dummy-not-a-real-key"
.venv\Scripts\python.exe -m pytest tests/unit tests/tools packages/artemis-client/tests -q
Remove-Item Env:GEMINI_API_KEY
.venv\Scripts\python.exe artemis_custom/scripts/smoke_mcp.py
.venv\Scripts\python.exe artemis_custom/scripts/check_forbidden_paths.py --base upstream/main
```

Two notes on running these:

- Call `pyright` through `python -m`. On Smart App Control machines, the
  generated `pyright.exe` launcher is blocked as well.
- No test in these gates needs a device, and none may touch one. Device tests are
  a separate, explicitly approved phase.

## Layout

```
NOTICE-EXCP.md                 attribution and modification notice
artemis_custom/README.md                 this file
artemis_custom/MAINTAINING.md            upstream sync, patch and release procedure
artemis_custom/CHANGELOG.md              release history of the custom distribution
artemis_custom/release.json              release metadata (upstream base, patches, lock hash, tests)
artemis_custom/patches/ARTEMIS-CUSTOM-000N-*.md    one document per custom ARTEMIS patch
artemis_custom/scripts/smoke_mcp.py      device-free MCP smoke test (also used by artemis-setup verify)
artemis_custom/scripts/check_forbidden_paths.py   forbidden files / secrets / notice gate
artemis_custom/ci/azure-pipelines.yml    Azure Pipelines definition of the same gates (optional, not registered)
tests/unit/excp/               custom ARTEMIS tests
```

## License

Google ARTEMIS is licensed under the Apache License 2.0 ([`../LICENSE`](../LICENSE), unchanged).
The custom changes are Copyright (c) Mohamed A. Elkhateeb and are licensed under the same
Apache License 2.0. See [`../NOTICE-EXCP.md`](../NOTICE-EXCP.md).
