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


"""Runs artemis_custom/scripts/smoke_mcp.py: both MCP servers start without an LLM key,
list their tools, ignore a project .env, and never wake a device."""

import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]


def test_mcp_servers_start_device_free_without_llm_key():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "artemis_custom" / "scripts" / "smoke_mcp.py"), "--json"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=600,
    )
    report = json.loads(proc.stdout)
    failed = [c for c in report["checks"] if not c["ok"]]
    assert proc.returncode == 0 and report["ok"], failed
    names = {c["check"] for c in report["checks"]}
    assert names == {"env-isolation", "mcp:artemis", "mcp:artemis-adb"}
