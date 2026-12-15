# ARTEMIS-CUSTOM-0001 — Dynamic device selection in the ADB MCP server

| Field | Value |
|---|---|
| Patch id | ARTEMIS-CUSTOM-0001 |
| Former id | EXCP-0001 |
| Upstream base | `351ca8422f7b5b54e80a9c1ce03a222e02415b6b` (google/artemis `main`) |
| Status | Included in `excp-1.0.0` |
| Upstream candidate | Yes — the change is generic and could be offered upstream |

## Problem

Upstream `artemis/mcp/adb_server.py` read `adb devices` once, silently used
`devices[0]` when no serial was pinned, and cached that controller for the life of
the MCP server. With two devices attached (for example an emulator and a phone),
commands could land on the wrong device. After a device was unplugged or
re-plugged, the cached controller kept pointing at a dead connection until Claude
Code reconnected the server.

## Change

Every `artemis-adb` command re-reads `adb devices -l` and resolves the target in
this order:

1. the explicit per-call `device_serial` argument;
2. the device chosen with the new `select_device` tool;
3. a pin in `ARTEMIS_DEVICE_ID` / `ADB_DEVICE_SERIAL`;
4. the single device in `device` state.

The command fails with an actionable message when:

- several devices are ready and none was chosen. It never falls back to "the first device";
- no device is ready;
- the requested serial is gone, `offline` or `unauthorized`.

Devices in the `unauthorized` or `offline` state are never used.

Each cached controller is keyed by serial and adb `transport_id`. It is dropped
when its device disconnects, goes offline, or reconnects with a new transport.

Cloud mode (`ARTEMIS_CLOUD_MODE=1`) keeps its original initialisation and never
queries the local adb server.

There are two new tools:

- `list_devices`: JSON with `devices`, `active` and `reason`;
- `select_device(serial)`: an empty string clears the choice.

## Files

| File | Change |
|---|---|
| `artemis/mcp/adb_server.py` | resolution logic, `list_devices`, `select_device`, modification notice |
| `artemis/core/diagnostics/device_smoke.py` | docstring updated, modification notice |
| `tests/fixtures/action_surfaces/adb_server_manifest.json` | schemas of the two new tools |
| `tests/unit/mcp/test_adb_server_device_selection.py` | new company tests (synthetic serials only) |

## Tests

`tests/unit/mcp/test_adb_server_device_selection.py` has 12 tests. They cover:

- the single emulator and the single phone cases;
- several devices with and without a selection;
- unplug and replug, including a new transport id;
- unauthorized and offline devices;
- explicit serial > selection > environment pin;
- cloud mode never touching local adb;
- the two tools.

`tests/unit/mcp/test_adb_server_contract.py` pins the tool manifest.

## Compatibility

`mobile_get_device_state` runs in the other server process (`artemis`) and does
not see a `select_device` choice. When several devices are attached, callers must
pass `device_serial` to it. The `artemis-flutter-qa` plugin documents this.
