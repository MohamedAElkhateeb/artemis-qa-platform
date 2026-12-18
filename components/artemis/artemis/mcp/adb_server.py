# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# Modified by Mohamed A. Elkhateeb (ARTEMIS-CUSTOM-0001, 2026-12-13):
# dynamic per-command device selection, list_devices and select_device tools.
# See artemis_custom/patches/ARTEMIS-CUSTOM-0001-dynamic-device-selection.md.
#
# Modified by Mohamed A. Elkhateeb (ARTEMIS-CUSTOM-0004, 2026-12-18):
# optional compact output for get_ui_hierarchy (default unchanged).
# See artemis_custom/patches/ARTEMIS-CUSTOM-0004-compact-hierarchy.md.

from collections.abc import Callable
import json
import logging
import os
from pathlib import Path
import sys
import textwrap
from typing import Any

# Ensure repository root is in sys.path when executed directly or via MCP runner
_REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

# pylint: disable=wrong-import-position
from adbutils import AdbClient
from mcp.server.fastmcp import Context, FastMCP

logger = logging.getLogger(__name__)

try:
    from mcp.server.fastmcp.server import Settings as FastMCPSettings

    FastMCPSettings.model_rebuild()
except Exception as exc:  # pylint: disable=broad-exception-caught
    # Best-effort compatibility shim for FastMCP/pydantic version drift.
    logger.debug("FastMCP Settings model_rebuild skipped: %s", exc, exc_info=True)

from artemis.clients.screen_client_factory import create_screen_client
from artemis.context import ArtemisContext, DeviceContext, DevicePlatform
from artemis.controllers.unified_controller import UnifiedMobileController
from artemis.mcp.compact_hierarchy import compact_elements
from artemis.platform import platform
from third_party.mobile_use.utils.app_launch_utils import launch_app_with_retries


def configure_stdio_mode() -> None:
    """Applies process-wide settings required when serving MCP over stdio.

    These are destructive to the host process (console logging is removed and the
    DataEngine IPC port is cleared), so they must only run when this module owns the
    process -- i.e. from the ``__main__`` block. Importing this module for its tools
    or for :func:`_get_controller` must leave the caller's logging and environment
    untouched.
    """
    # Redirect stdio to prevent logs from breaking MCP JSON-RPC protocol and causing deadlocks.
    try:
        from artemis.config import settings

        log_path = Path(settings.TRACES_PATH) / "mcp_server.log"
    except Exception:
        log_path = Path("traces") / "mcp_server.log"

    log_path.parent.mkdir(parents=True, exist_ok=True)

    for name in ["artemis", __name__]:
        log_instance = logging.getLogger(name)
        log_instance.setLevel(logging.DEBUG)
        log_instance.propagate = False
        # Remove standard streams handlers
        log_instance.handlers = [
            h for h in log_instance.handlers if not isinstance(h, logging.StreamHandler)
        ]
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s | %(name)s | %(levelname)s | %(message)s"))
        log_instance.addHandler(fh)

    logger.info("MCP Server Python process fully started. Configuring FastMCP service...")

    # Avoid concurrent SQLite WAL locks by blocking child processes from connecting
    # to the primary DataEngine.
    os.environ["ARTEMIS_IPC_PORT"] = ""


# Create minimal MCP server
mcp = FastMCP("Android_ADB_Controller")


def _tool_description(fn: Callable[..., Any]) -> str:
    """Returns ``fn``'s docstring normalized identically on every Python version.

    FastMCP publishes ``__doc__`` verbatim as the tool description. Python 3.13+
    strips the common indentation of docstring continuation lines at compile time,
    while 3.12 keeps it, so the schema external MCP clients see would otherwise
    depend on the interpreter. This reproduces the 3.13 form (first line as-is,
    remaining lines dedented, whitespace-only lines emptied); it is a no-op there.
    """
    first, sep, rest = (fn.__doc__ or "").partition("\n")
    return first + sep + textwrap.dedent(rest)


def _tool() -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """``mcp.tool()`` with a Python-version-independent description."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        return mcp.tool(description=_tool_description(fn))(fn)

    return decorator


_GLOBAL_CONTROLLER = None  # cloud mode only
#: serial -> (adb transport_id, controller). Validated against `adb devices -l`
#: on every call, so an entry never outlives its device connection.
_CONTROLLERS: dict[str, tuple[str | None, Any]] = {}
#: Serial chosen with the ``select_device`` tool when several devices are attached.
#: Dropped as soon as that device is no longer ready.
_SELECTED_SERIAL: str | None = None
_CLOUD_CONTROLLERS: dict[str, Any] = {}


class DeviceSelectionError(Exception):
    """No single device can be chosen safely; the message tells the user what to do."""


def _adb_endpoint() -> tuple[str, int]:
    host = os.environ.get("ADB_HOST", "localhost")
    port_str = os.environ.get("ADB_PORT", "5037")
    port = int(port_str) if port_str.isdigit() else 5037
    if "ADB_SERVER_SOCKET" not in os.environ and (host != "localhost" or port != 5037):
        os.environ["ADB_SERVER_SOCKET"] = f"tcp:{host}:{port}"
    return host, port


def _list_devices(adb: AdbClient) -> list[dict[str, Any]]:
    """All devices the adb server reports right now, including offline/unauthorized."""
    devices = []
    for info in adb.list(extended=True):
        tags = info.tags or {}
        devices.append(
            {
                "serial": info.serial,
                "state": info.state,
                "model": tags.get("model"),
                "transport_id": tags.get("transport_id"),
                "is_emulator": info.serial.startswith("emulator-"),
            }
        )
    return devices


def _describe(devices: list[dict[str, Any]]) -> str:
    return ", ".join(
        f"{d['serial']} ({d.get('model') or 'unknown model'}, {d['state']})" for d in devices
    )


def _resolve_serial(devices: list[dict[str, Any]], device_serial: str | None) -> tuple[str, str]:
    """Pick the target from the devices connected *now*. Returns (serial, reason).

    Order: explicit ``device_serial`` argument, then the ``select_device`` choice,
    then an ``ARTEMIS_DEVICE_ID`` / ``ADB_DEVICE_SERIAL`` pin if one is set, then
    the single ready device. Never falls back to "the first device" when several
    are ready, and never reuses a serial that is gone or not in ``device`` state.
    """
    global _SELECTED_SERIAL
    ready = [d for d in devices if d["state"] == "device"]
    ready_serials = {d["serial"] for d in ready}
    not_ready = [d for d in devices if d["state"] != "device"]

    def _require(serial: str, source: str) -> tuple[str, str]:
        if serial in ready_serials:
            return serial, source
        seen = next((d for d in devices if d["serial"] == serial), None)
        state = seen["state"] if seen else "not connected"
        raise DeviceSelectionError(
            f"Device '{serial}' ({source}) is {state}. Connected now: "
            f"{_describe(devices) or 'none'}."
        )

    if device_serial:
        return _require(device_serial, "requested by the caller")

    if _SELECTED_SERIAL:
        if _SELECTED_SERIAL in ready_serials:
            return _SELECTED_SERIAL, "selected with select_device"
        logger.warning(
            "Selected device %s is no longer ready; re-discovering devices.", _SELECTED_SERIAL
        )
        _SELECTED_SERIAL = None

    pinned = os.environ.get("ARTEMIS_DEVICE_ID") or os.environ.get("ADB_DEVICE_SERIAL")
    if pinned:
        return _require(pinned, "pinned by ARTEMIS_DEVICE_ID/ADB_DEVICE_SERIAL")

    if len(ready) == 1:
        return ready[0]["serial"], "only ready device"
    if not ready:
        extra = f" Not ready: {_describe(not_ready)}." if not_ready else ""
        raise DeviceSelectionError(
            "No Android device is connected and ready. Connect a phone (USB debugging on,"
            " authorized) or start an emulator, then retry." + extra
        )
    raise DeviceSelectionError(
        f"{len(ready)} devices are connected: {_describe(ready)}. Ask the user which one to"
        " test on, then call select_device(serial=...) - or disconnect the others."
    )


def _get_controller(device_serial: str | None = None):
    """Return a controller for the device connected *now*.

    The device list is read from adb on every call (cheap: one ``host:devices-l``
    request); only the controller object is cached, per serial and adb
    transport, and it is dropped when that device disconnects, goes offline or
    reconnects with a new transport.
    """
    global _GLOBAL_CONTROLLER, _CONTROLLERS

    if os.environ.get("ARTEMIS_CLOUD_MODE") == "1":
        return _get_cloud_controller(device_serial)

    host, port = _adb_endpoint()
    adb = AdbClient(host=host, port=port)
    devices = _list_devices(adb)

    # Forget controllers whose device is gone, offline or reconnected.
    live = {d["serial"]: d["transport_id"] for d in devices if d["state"] == "device"}
    for serial in list(_CONTROLLERS):
        if serial not in live or _CONTROLLERS[serial][0] != live[serial]:
            logger.info("Dropping cached controller for %s (disconnected or reconnected).", serial)
            del _CONTROLLERS[serial]

    serial, reason = _resolve_serial(devices, device_serial)
    if serial in _CONTROLLERS:
        logger.info("Device for this command: %s (%s, cached).", serial, reason)
        return _CONTROLLERS[serial][1]

    logger.info("Device for this command: %s (%s, new controller).", serial, reason)
    controller = _build_adb_controller(adb, serial)
    _CONTROLLERS[serial] = (live[serial], controller)
    return controller


def _get_cloud_controller(device_serial: str | None = None):
    """Cloud-mode controller: the original lazy initialisation, unchanged."""
    global _GLOBAL_CONTROLLER
    target_serial = (
        device_serial or os.environ.get("ARTEMIS_DEVICE_ID") or os.environ.get("ADB_DEVICE_SERIAL")
    )
    if target_serial and target_serial in _CLOUD_CONTROLLERS:
        return _CLOUD_CONTROLLERS[target_serial]
    if not target_serial and _GLOBAL_CONTROLLER is not None:
        return _GLOBAL_CONTROLLER

    logger.info(
        "GCP CLOUD MODE active: initializing CloudMobileDeviceController via UnifiedMobileController..."
    )
    resolved_serial = target_serial or "cloud_device"
    ctx = ArtemisContext(
        device=DeviceContext(
            platform=DevicePlatform.ANDROID,
            device_id=resolved_serial,
            width=1080,
            height=2400,
        )
    )
    controller = UnifiedMobileController(ctx=ctx)
    if resolved_serial:
        _CLOUD_CONTROLLERS[resolved_serial] = controller
    if _GLOBAL_CONTROLLER is None:
        _GLOBAL_CONTROLLER = controller
    return controller


def _build_adb_controller(adb: AdbClient, device_id: str):
    """Create the controller for one device (body of the original lazy init)."""
    # Observer path: the helper is used only when it is already installed and
    # running; nothing is installed from here (that happens inside a task's
    # device-lock boundary or via `artemis helper install`).
    ui_client = create_screen_client(device_id)
    try:
        ui_data = ui_client.get_screen_data()
        width, height = ui_data.width, ui_data.height
    except Exception as e:
        logger.warning(f"Failed initial screen data check, using defaults: {e}")
        width, height = 1080, 2400

    ctx = ArtemisContext(
        trace_id="mcp-session",
        device=DeviceContext(
            host_platform=platform.os_type.name,
            mobile_platform=DevicePlatform.ANDROID,
            device_id=device_id,
            device_width=width,
            device_height=height,
        ),
        adb_client=adb,
        ui_adb_client=ui_client,
    )

    controller = UnifiedMobileController(ctx)
    logger.info(f"Lazy device controller fully initialized for device: {device_id}")
    return controller


# Shared with the in-process actuator layer; this stdio server keeps its legacy
# pixel-space contract for external MCP clients, but the element/focus logic has a
# single implementation in artemis.mcp.actuators.adb.
from artemis.mcp.actuators.adb import (  # noqa: E402  pylint: disable=wrong-import-position
    ensure_focus_at_coords as _ensure_focus_at_coords,
)


@_tool()
async def tap(
    ctx: Context,
    coordinates: list[int],
    times: int = 1,
    delay_ms: int = 100,
) -> str:
    """Taps on the screen at coordinates.

    'coordinates' is a list [x, y].
    'times' is the number of consecutive clicks (default 1).
    'delay_ms' is the delay in milliseconds between consecutive clicks (default
    100).
    """
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    if len(coordinates) != 2:
        return "Error: coordinates must be [x, y]"

    result = await controller.tap_at(
        x=coordinates[0], y=coordinates[1], times=times, delay_ms=delay_ms
    )

    if result.error:
        return f"Error: {result.error}"
    return "Success"


@_tool()
async def long_press_on(
    ctx: Context,
    coordinates: list[int],
    duration: int = 1000,
) -> str:
    """Long presses on the screen at coordinates.

    'coordinates' is a list [x, y].
    'duration' is in milliseconds (default 1000).
    """
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    if len(coordinates) != 2:
        return "Error: coordinates must be [x, y]"

    result = await controller.tap_at(
        x=coordinates[0],
        y=coordinates[1],
        long_press=True,
        long_press_duration=duration,
    )

    if result.error:
        return f"Error: {result.error}"
    return "Success"


@_tool()
async def swipe(
    ctx: Context,
    coordinates: list[int],
    duration: int = 400,
) -> str:
    """Swipes from start coordinates to end coordinates.

    'coordinates' is a list [start_x, start_y, end_x, end_y].
    'duration' is in milliseconds (default 400).

    Set duration >= 1000 to drag-and-drop. Drag slightly past the target
    position to trigger reordering.
    """
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    if len(coordinates) != 4:
        return "Error: coordinates must be [start_x, start_y, end_x, end_y]"

    error = await controller.swipe_coords(
        start_x=coordinates[0],
        start_y=coordinates[1],
        end_x=coordinates[2],
        end_y=coordinates[3],
        duration=duration,
    )
    if error:
        return f"Error: {error}"
    return "Success"


@_tool()
async def back(ctx: Context) -> str:
    """Simulates pressing the system back button."""
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    success = await controller.go_back()
    return "Success" if success else "Failed"


@_tool()
async def launch_app(ctx: Context, package_name: str) -> str:
    """Launches an application by its Android package name with retries and smart polling."""
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    success, error_msg = await launch_app_with_retries(controller.ctx, package_name)
    return "Success" if success else f"Failed: {error_msg}"


@_tool()
async def stop_app(ctx: Context, package_name: str) -> str:
    """Force stops an application by its Android package name."""
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    success = await controller.terminate_app(package_name)
    return "Success" if success else "Failed"


@_tool()
async def open_link(ctx: Context, url: str) -> str:
    """Opens a URL or deep link on the device."""
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    success = await controller.open_url(url)
    return "Success" if success else "Failed"


@_tool()
async def focus_and_input_text(
    ctx: Context,
    coordinates: list[int],
    text: str,
    clear_before_input: bool = False,
) -> str:
    """Focuses on a UI element at coordinates and inputs text.

    'coordinates' is a list [x, y] to tap first to gain focus.
    'clear_before_input' if True, clears all existing text before typing. If False, appends text at the end of existing content.
    'text' supports multi-line content with '\\n'.
    """
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    if len(coordinates) != 2:
        return "Error: coordinates must be [x, y]"

    err = await _ensure_focus_at_coords(controller, coordinates[0], coordinates[1])
    if err:
        return f"Error focusing element: {err}"

    if clear_before_input:
        success = await controller.erase_text()
        if not success:
            return "Failed to clear existing text"
    else:
        # Move cursor to the end for reliable append
        await controller.press_key("123")

    success = await controller.type_text(text, clear_existing=False)
    return "Success" if success else "Failed"


@_tool()
async def focus_and_clear_text(
    ctx: Context,
    coordinates: list[int],
) -> str:
    """Focuses on a UI element at coordinates and clears its text content.

    'coordinates' is a list [x, y] to tap first to gain focus.
    """
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    if len(coordinates) != 2:
        return "Error: coordinates must be [x, y]"

    err = await _ensure_focus_at_coords(controller, coordinates[0], coordinates[1])
    if err:
        return f"Error focusing element: {err}"

    success = await controller.erase_text()
    return "Success" if success else "Failed"


@_tool()
async def erase_one_char(ctx: Context) -> str:
    """Erases a single character (simulates Backspace)."""
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    success = await controller.erase_text(nb_chars=1)
    return "Success" if success else "Failed"


@_tool()
async def press_key(ctx: Context, keycode: str) -> str:
    """Presses a specific Android key event (e.g., KEYCODE_ENTER, KEYCODE_HOME)."""
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    try:
        success = await controller.press_key(keycode)
        return "Success" if success else "Failed"
    except Exception as e:
        return f"Error: {e}"


@_tool()
async def take_screenshot(ctx: Context) -> str:
    """Takes a screenshot of the device screen.

    Returns the screenshot as a base64 encoded JPEG string.
    """
    try:
        controller = _get_controller()
    except Exception as e:
        return f"Error: Controller lazy initialization failed: {e}"

    try:
        screenshot_b64 = await controller.take_screenshot()
        return screenshot_b64
    except Exception as e:
        return f"Error: {e}"


@_tool()
async def get_ui_hierarchy(ctx: Context, compact: bool = False) -> str:
    """Retrieves the current UI elements hierarchy from the device.

    By default returns the full element list as JSON. With 'compact' true, returns
    one text line per element that has text, content-desc, hint, resource-id or a
    flag (clickable, checked, disabled, ...), with the same pixel bounds and an
    index into the full list. About a tenth of the size of the full list.
    """
    try:
        controller = _get_controller()
    except Exception as e:
        logger.exception("Failed to initialize controller in get_ui_hierarchy")
        raise e

    try:
        elements = await controller.get_ui_elements()
        if compact:
            return compact_elements(elements)
        return json.dumps(elements)
    except Exception as e:
        logger.exception("Failed to get UI elements in get_ui_hierarchy")
        raise e


@_tool()
async def list_devices(ctx: Context) -> str:
    """Lists the Android devices connected right now and which one commands will use.

    Returns JSON: 'devices' (serial, state, model, is_emulator), 'active' (the
    serial the next command will target, or null) and 'reason' (why, or what the
    user must do: several devices need select_device, none connected, ...).
    """
    try:
        host, port = _adb_endpoint()
        devices = _list_devices(AdbClient(host=host, port=port))
    except Exception as e:
        return f"Error: cannot read the device list from adb: {e}"
    try:
        active, reason = _resolve_serial(devices, None)
    except DeviceSelectionError as e:
        active, reason = None, str(e)
    public = [{k: d[k] for k in ("serial", "state", "model", "is_emulator")} for d in devices]
    return json.dumps({"devices": public, "active": active, "reason": reason})


@_tool()
async def select_device(ctx: Context, serial: str) -> str:
    """Chooses the device to test on when several are connected.

    'serial' must be a connected device in the 'device' state (see list_devices).
    The choice lasts until that device disconnects or goes offline; then devices
    are discovered again. Pass an empty string to clear the choice.
    """
    global _SELECTED_SERIAL
    if not serial:
        _SELECTED_SERIAL = None
        return "Success: selection cleared"
    try:
        host, port = _adb_endpoint()
        devices = _list_devices(AdbClient(host=host, port=port))
    except Exception as e:
        return f"Error: cannot read the device list from adb: {e}"
    match = next((d for d in devices if d["serial"] == serial), None)
    if match is None or match["state"] != "device":
        state = match["state"] if match else "not connected"
        return (
            f"Error: device '{serial}' is {state}. Connected now: {_describe(devices) or 'none'}."
        )
    _SELECTED_SERIAL = serial
    logger.info("Device selected by the user: %s", serial)
    return f"Success: commands now target {serial} ({match.get('model') or 'unknown model'})"


if __name__ == "__main__":
    from artemis.runtime import shutdown_awake_service, start_awake_service

    configure_stdio_mode()
    start_awake_service()
    try:
        mcp.run(transport="stdio")
    finally:
        shutdown_awake_service()
