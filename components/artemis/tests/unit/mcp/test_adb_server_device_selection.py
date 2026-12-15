# Copyright (c) Mohamed A. Elkhateeb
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
# Custom ARTEMIS test (ARTEMIS-CUSTOM-0001). See artemis_custom/patches/ARTEMIS-CUSTOM-0001-dynamic-device-selection.md.

"""Dynamic device selection in the stdio ADB MCP server.

Every command re-reads `adb devices -l`; these tests swap the device list between
calls the way plugging / unplugging a phone or emulator does, and check that no
command ever reaches a serial that is gone, offline, or ambiguous.
"""

import json
from types import SimpleNamespace

import pytest

from artemis.mcp import adb_server

EMULATOR = ("emulator-5554", "sdk_gphone64_x86_64", "1")
PHONE = ("TESTPHONE0001", "test_phone", "7")


class _FakeAdb:
    """Stands in for adbutils.AdbClient; `devices` is the live `adb devices -l`."""

    devices: list[tuple[str, str, str, str]] = []  # (serial, state, model, transport_id)

    def __init__(self, host=None, port=None):
        pass

    def list(self, extended=False):
        return [
            SimpleNamespace(serial=s, state=st, tags={"model": m, "transport_id": t})
            for s, st, m, t in _FakeAdb.devices
        ]


def _plug(*devs, state="device"):
    _FakeAdb.devices = [(s, state, m, t) for s, m, t in devs]


@pytest.fixture(autouse=True)
def _fake_adb(monkeypatch):
    built: list[str] = []

    def _build(adb, serial):
        built.append(serial)
        return SimpleNamespace(serial=serial, build_no=len(built))

    monkeypatch.setattr(adb_server, "AdbClient", _FakeAdb)
    monkeypatch.setattr(adb_server, "_build_adb_controller", _build)
    monkeypatch.delenv("ARTEMIS_DEVICE_ID", raising=False)
    monkeypatch.delenv("ADB_DEVICE_SERIAL", raising=False)
    monkeypatch.delenv("ARTEMIS_CLOUD_MODE", raising=False)
    adb_server._CONTROLLERS.clear()
    adb_server._SELECTED_SERIAL = None
    _FakeAdb.devices = []
    yield built
    adb_server._CONTROLLERS.clear()
    adb_server._SELECTED_SERIAL = None


def test_1_emulator_alone_is_picked():
    _plug(EMULATOR)
    assert adb_server._get_controller().serial == "emulator-5554"


def test_2_single_phone_is_picked():
    _plug(PHONE)
    assert adb_server._get_controller().serial == "TESTPHONE0001"


def test_3_swap_device_mid_session_uses_the_new_one(_fake_adb):
    _plug(EMULATOR)
    assert adb_server._get_controller().serial == "emulator-5554"
    _plug(PHONE)  # emulator closed, phone plugged in
    assert adb_server._get_controller().serial == "TESTPHONE0001"
    assert "emulator-5554" not in adb_server._CONTROLLERS  # old serial forgotten
    _plug(EMULATOR)  # and back again
    assert adb_server._get_controller().serial == "emulator-5554"
    assert _fake_adb == ["emulator-5554", "TESTPHONE0001", "emulator-5554"]


def test_3b_same_serial_reconnected_gets_a_fresh_controller(_fake_adb):
    _plug(PHONE)
    first = adb_server._get_controller()
    assert adb_server._get_controller() is first  # cached while connected
    _plug(("TESTPHONE0001", "test_phone", "9"))  # USB replug: new transport id
    assert adb_server._get_controller() is not first


def test_4_two_devices_refuse_to_guess_then_honour_select_device():
    _plug(EMULATOR, PHONE)
    with pytest.raises(adb_server.DeviceSelectionError, match="2 devices are connected"):
        adb_server._get_controller()
    adb_server._SELECTED_SERIAL = "TESTPHONE0001"
    assert adb_server._get_controller().serial == "TESTPHONE0001"


def test_4b_selected_device_unplugged_rediscovers_instead_of_reusing_it():
    _plug(EMULATOR, PHONE)
    adb_server._SELECTED_SERIAL = "TESTPHONE0001"
    assert adb_server._get_controller().serial == "TESTPHONE0001"
    _plug(EMULATOR)  # the selected phone is unplugged
    assert adb_server._get_controller().serial == "emulator-5554"
    assert adb_server._SELECTED_SERIAL is None


def test_5_no_devices_stops_with_a_clear_message():
    _plug()
    with pytest.raises(adb_server.DeviceSelectionError, match="No Android device is connected"):
        adb_server._get_controller()


def test_offline_or_unauthorized_device_is_never_used():
    _FakeAdb.devices = [("TESTPHONE0001", "unauthorized", "test_phone", "7")]
    with pytest.raises(adb_server.DeviceSelectionError, match="unauthorized"):
        adb_server._get_controller()
    _FakeAdb.devices = [
        ("TESTPHONE0001", "offline", "test_phone", "7"),
        ("emulator-5554", "device", "sdk", "1"),
    ]
    assert adb_server._get_controller().serial == "emulator-5554"


def test_explicit_serial_must_be_ready():
    _plug(EMULATOR)
    with pytest.raises(adb_server.DeviceSelectionError, match="not connected"):
        adb_server._get_controller(device_serial="TESTPHONE0001")
    assert adb_server._get_controller(device_serial="emulator-5554").serial == "emulator-5554"


@pytest.mark.asyncio
async def test_tools_report_and_select():
    _plug(EMULATOR, PHONE)
    listing = json.loads(await adb_server.list_devices(None))
    assert listing["active"] is None and "select_device" in listing["reason"]
    assert await adb_server.select_device(None, "nope") == (
        "Error: device 'nope' is not connected. Connected now: "
        "emulator-5554 (sdk_gphone64_x86_64, device), TESTPHONE0001 (test_phone, device)."
    )
    assert (await adb_server.select_device(None, "emulator-5554")).startswith("Success")
    assert json.loads(await adb_server.list_devices(None))["active"] == "emulator-5554"
    # A device command reports the problem instead of acting on a guessed device.
    adb_server._SELECTED_SERIAL = None
    assert (await adb_server.back(None)).startswith("Error: Controller lazy initialization failed")


def test_explicit_serial_beats_selection_and_env_pin(monkeypatch):
    _plug(EMULATOR, PHONE)
    monkeypatch.setenv("ARTEMIS_DEVICE_ID", "emulator-5554")
    adb_server._SELECTED_SERIAL = "emulator-5554"
    assert adb_server._get_controller(device_serial="TESTPHONE0001").serial == "TESTPHONE0001"
    # Without an explicit serial the select_device choice wins over the env pin.
    adb_server._SELECTED_SERIAL = "TESTPHONE0001"
    assert adb_server._get_controller().serial == "TESTPHONE0001"
    adb_server._SELECTED_SERIAL = None
    assert adb_server._get_controller().serial == "emulator-5554"


def test_cloud_mode_never_reads_local_adb(monkeypatch):
    class _NoAdb:
        def __init__(self, *a, **k):
            raise AssertionError("cloud mode must not query the local adb server")

    made = []
    monkeypatch.setattr(adb_server, "AdbClient", _NoAdb)
    monkeypatch.setattr(
        adb_server, "UnifiedMobileController", lambda ctx: made.append(ctx) or "cloud-ctrl"
    )
    monkeypatch.setattr(adb_server, "_GLOBAL_CONTROLLER", None)
    adb_server._CLOUD_CONTROLLERS.clear()
    monkeypatch.setenv("ARTEMIS_CLOUD_MODE", "1")
    assert adb_server._get_controller() == "cloud-ctrl"
    assert adb_server._get_controller() == "cloud-ctrl"
    assert len(made) == 1
    adb_server._CLOUD_CONTROLLERS.clear()
