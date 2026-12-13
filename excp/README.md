# ARTEMIS — EXCP internal distribution

This is Google's ARTEMIS (Apache-2.0) with three small company patches. Claude Code
uses it as its **Android device observation and automation layer**. Claude is the
test brain; ARTEMIS only takes screenshots, reads the UI hierarchy and sends
taps, swipes and text. No LLM key is needed, and none is used.

Colleagues do **not** clone this repository by hand. The `artemis-setup` Claude
Code plugin installs a pinned release of it and registers the MCP servers. See
that plugin's `INSTALL.md`.

## What is different from upstream

| Patch | Why | Doc |
|---|---|---|
| EXCP-0001 | Commands always reach the right device; a phone can be unplugged or swapped without reconnecting MCP; several devices → explicit choice | [patches/EXCP-0001](patches/EXCP-0001-dynamic-device-selection.md) |
| EXCP-0002 | No LLM key needed: a missing key is "optional", not "blocked" | [patches/EXCP-0002](patches/EXCP-0002-optional-llm-credentials.md) |
| EXCP-0003 | A Flutter project's `.env` (its API keys) is never loaded into ARTEMIS | [patches/EXCP-0003](patches/EXCP-0003-env-isolation.md) |

Everything else is upstream, unchanged. The upstream base commit is in
[`release.json`](release.json).

## MCP servers

The setup plugin registers them at user scope:

| Name | Command | Tools used by the company |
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
`wm dismiss-keyguard` on every attached device. The company rule is that a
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

Device-free gates. These are the same as upstream CI plus the EXCP checks:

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
.venv\Scripts\python.exe excp/scripts/smoke_mcp.py
.venv\Scripts\python.exe excp/scripts/check_forbidden_paths.py --base upstream/main
```

Two notes on running these:

- Call `pyright` through `python -m`. On Smart App Control machines, the
  generated `pyright.exe` launcher is blocked as well.
- No test in these gates needs a device, and none may touch one. Device tests are
  a separate, explicitly approved phase.

## Layout

```
NOTICE-EXCP.md                 attribution and modification notice
excp/README.md                 this file
excp/MAINTAINING.md            upstream sync, patch and release procedure
excp/CHANGELOG.md              company release history
excp/release.json              release metadata (upstream base, patches, lock hash, tests)
excp/patches/EXCP-000N-*.md    one document per company patch
excp/scripts/smoke_mcp.py      device-free MCP smoke test (also used by artemis-setup verify)
excp/scripts/check_forbidden_paths.py   forbidden files / secrets / notice gate
excp/ci/azure-pipelines.yml    pipeline definition (not registered yet)
tests/unit/excp/               company tests
```

## Approvals

Publishing needs these approvals; none of them is implied by this repository:

1. **Legal/Engineering redistribution approval.** This covers hosting the modified
   Apache-2.0 code in Azure DevOps and distributing it to colleagues.
2. **Copyright holder and licence for EXCP changes.** The headers use
   "ExProtectionProduects (EXCP)" and Apache-2.0 until Legal confirms them.
3. **Reviewer Team approval** for every pull request into `main`. This is a
   project-wide branch policy.
