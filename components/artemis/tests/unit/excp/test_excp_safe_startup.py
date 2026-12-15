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


"""Custom ARTEMIS safe startup: with ARTEMIS_KEEP_DEVICE_AWAKE=false nothing touches a device."""

import pytest

from artemis.runtime import awake_service


@pytest.fixture
def forbid_adb(monkeypatch):
    calls = []

    def _forbidden(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("the awake service must not run adb when disabled")

    monkeypatch.setattr(awake_service, "AdbClient", _forbidden)
    monkeypatch.setattr(awake_service.subprocess, "run", _forbidden)
    monkeypatch.setattr(awake_service, "_run_awake_adb_command", _forbidden)
    monkeypatch.setenv("ARTEMIS_KEEP_DEVICE_AWAKE", "false")
    monkeypatch.delenv("ARTEMIS_CLOUD_MODE", raising=False)
    return calls


@pytest.mark.parametrize("value", ["false", "0", "no", "off", "FALSE"])
def test_flag_values_disable_the_service(monkeypatch, value):
    monkeypatch.setenv("ARTEMIS_KEEP_DEVICE_AWAKE", value)
    assert awake_service._awake_enabled() is False


def test_disabled_service_never_discovers_or_wakes_devices(forbid_adb, monkeypatch):
    monkeypatch.setenv("ARTEMIS_DEVICE_ID", "TESTPHONE0001")
    assert awake_service._discover_connected_device_ids() == []
    assert awake_service.ensure_device_awake("TESTPHONE0001") is None
    awake_service.start_awake_service()
    awake_service.start_awake_service(["TESTPHONE0001"])
    awake_service.shutdown_awake_service()
    assert forbid_adb == []
