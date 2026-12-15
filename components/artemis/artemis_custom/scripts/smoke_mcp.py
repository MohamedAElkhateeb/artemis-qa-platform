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

"""Device-free smoke test for the two ARTEMIS MCP servers (Custom ARTEMIS distribution).

Starts ``python -m mcp_server`` and ``python -m artemis.mcp.adb_server`` over
stdio, performs the MCP ``initialize`` handshake and ``tools/list``, and checks
the expected tools. It never calls a tool, so no device is touched.

The servers run:
  * with every LLM / OCR key variable removed (ARTEMIS-CUSTOM-0002: no LLM key needed),
  * from a temporary "Flutter project" directory whose ``.env`` holds sentinel
    secrets that must never be loaded or printed (ARTEMIS-CUSTOM-0003),
  * with ``ARTEMIS_KEEP_DEVICE_AWAKE=false`` and ``ARTEMIS_HELPER_AUTO_INSTALL=false``
    so startup never wakes, unlocks or provisions a device.

Standard library only. Exit code 0 when every check passes, 1 otherwise.

Usage:
  python artemis_custom/scripts/smoke_mcp.py [--python PY] [--root DIR] [--app-dir DIR] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any

EXPECTED_TOOLS: dict[str, set[str]] = {
    "artemis": {
        "mobile_run_task",
        "mobile_manage_task",
        "mobile_get_device_state",
        "mobile_inspect_trace",
        "mobile_diagnose",
    },
    "artemis-adb": {
        "tap",
        "long_press_on",
        "swipe",
        "back",
        "launch_app",
        "stop_app",
        "open_link",
        "focus_and_input_text",
        "focus_and_clear_text",
        "erase_one_char",
        "press_key",
        "take_screenshot",
        "get_ui_hierarchy",
        "list_devices",
        "select_device",
    },
}

SERVER_MODULES: dict[str, str] = {
    "artemis": "mcp_server",
    "artemis-adb": "artemis.mcp.adb_server",
}

#: Variables that carry LLM / OCR credentials; removed before starting servers.
CREDENTIAL_VARS = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "GCP_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPEN_ROUTER_API_KEY",
    "OPENROUTER_API_KEY",
    "XAI_API_KEY",
    "DEEPSEEK_API_KEY",
    "GROQ_API_KEY",
    "OCR_API_KEY",
    "VISION_API_KEY",
    "API_KEY",
    "OPENAI_BASE_URL",
    "OLLAMA_BASE_URL",
    "VLLM_BASE_URL",
    "VERTEX_AI_PROJECT",
    "ARTEMIS_REQUIRE_LLM",
)

SENTINEL = "EXCP_SMOKE_SENTINEL_DO_NOT_LOAD_7f3a9c"
APP_MARKER = "EXCP_SMOKE_APP_ENV_MARKER"

_ISOLATION_PROBE = f"""
import json, os
from artemis.config import settings
from artemis.runtime.awake_service import _awake_enabled
keys = [settings.get_api_key(p) for p in ("google", "openai", "anthropic", "ocr")]
loaded = [k.get_secret_value() for k in keys if k is not None]
print(json.dumps({{
    "sentinel_in_settings": any("{SENTINEL}" in v for v in loaded),
    "sentinel_in_environ": any("{SENTINEL}" in v for v in os.environ.values()),
    "any_llm_key": any(k is not None for k in keys[:3]),
    "app_marker": os.environ.get("{APP_MARKER}"),
    "awake_enabled": _awake_enabled(),
}}))
"""


def default_root() -> Path:
    return Path(__file__).resolve().parents[2]


def server_env(root: Path, app_dir: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in CREDENTIAL_VARS}
    env.update(
        {
            "PYTHONPATH": str(root),
            "PYTHONUNBUFFERED": "1",
            "PYTHONIOENCODING": "utf-8",
            "ARTEMIS_KEEP_DEVICE_AWAKE": "false",
            "ARTEMIS_HELPER_AUTO_INSTALL": "false",
            "ARTEMIS_APP_DIR": str(app_dir),
        }
    )
    return env


def make_fake_flutter_project(parent: Path) -> Path:
    project = parent / "fake_flutter_project"
    project.mkdir(parents=True, exist_ok=True)
    (project / "pubspec.yaml").write_text("name: fake_app\n", encoding="utf-8")
    (project / ".env").write_text(
        f"GEMINI_API_KEY={SENTINEL}\nGOOGLE_API_KEY={SENTINEL}\n"
        f"OCR_API_KEY={SENTINEL}\nOPENAI_API_KEY={SENTINEL}\n",
        encoding="utf-8",
    )
    return project


class _Server:
    def __init__(self, cmd: list[str], cwd: Path, env: dict[str, str]):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=flags,
        )
        self.lines: queue.Queue[bytes] = queue.Queue()
        self.stdout_log: list[str] = []
        self.stderr_log: list[str] = []
        threading.Thread(target=self._pump_out, daemon=True).start()
        threading.Thread(target=self._pump_err, daemon=True).start()

    def _pump_out(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.lines.put(line)

    def _pump_err(self) -> None:
        assert self.proc.stderr is not None
        for line in self.proc.stderr:
            self.stderr_log.append(line.decode("utf-8", "replace"))

    def send(self, message: dict[str, Any]) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def request(self, msg_id: int, method: str, params: dict[str, Any], timeout: float) -> dict:
        self.send({"jsonrpc": "2.0", "id": msg_id, "method": method, "params": params})
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"no response to {method} within {timeout:.0f}s")
            if self.proc.poll() is not None and self.lines.empty():
                raise RuntimeError(f"server exited with code {self.proc.returncode}")
            try:
                raw = self.lines.get(timeout=min(remaining, 0.5))
            except queue.Empty:
                continue
            text = raw.decode("utf-8", "replace").strip()
            self.stdout_log.append(text)
            try:
                payload = json.loads(text)
            except json.JSONDecodeError:
                continue  # non-protocol noise; recorded in stdout_log
            if payload.get("id") == msg_id:
                return payload

    def close(self) -> None:
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)


def check_server(
    name: str, python: str, cwd: Path, env: dict[str, str], timeout: float
) -> dict[str, Any]:
    result: dict[str, Any] = {"check": f"mcp:{name}", "ok": False}
    server = _Server([python, "-m", SERVER_MODULES[name]], cwd, env)
    try:
        init = server.request(
            1,
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "excp-smoke", "version": "1.0"},
            },
            timeout,
        )
        if "result" not in init:
            result["error"] = f"initialize failed: {init.get('error')}"
            return result
        result["server_info"] = init["result"].get("serverInfo")
        server.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        listing = server.request(2, "tools/list", {}, timeout)
        tools = {t["name"] for t in listing.get("result", {}).get("tools", [])}
        missing = sorted(EXPECTED_TOOLS[name] - tools)
        result["tools"] = sorted(tools)
        result["missing_tools"] = missing
        result["ok"] = not missing
        if missing:
            result["error"] = f"missing tools: {missing}"
    except Exception as exc:  # noqa: BLE001 - reported as a failed check
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        server.close()
        output = "\n".join(server.stdout_log + server.stderr_log)
        result["sentinel_printed"] = SENTINEL in output
        if result["sentinel_printed"]:
            result["ok"] = False
            result["error"] = "a secret from the project .env appeared in server output"
        if not result["ok"]:
            result["stderr_tail"] = "".join(server.stderr_log[-15:])[-3000:]
    return result


def check_isolation(python: str, cwd: Path, env: dict[str, str], timeout: float) -> dict:
    result: dict[str, Any] = {"check": "env-isolation", "ok": False}
    try:
        proc = subprocess.run(
            [python, "-c", _ISOLATION_PROBE],
            cwd=str(cwd),
            env=env,
            capture_output=True,
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        result["error"] = "isolation probe timed out"
        return result
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    last = next((ln for ln in reversed(out.splitlines()) if ln.startswith("{")), None)
    if proc.returncode != 0 or last is None:
        result["error"] = f"probe failed (exit {proc.returncode}): {err[-1500:]}"
        return result
    facts = json.loads(last)
    result.update(facts)
    problems = []
    if facts["sentinel_in_settings"] or facts["sentinel_in_environ"]:
        problems.append("the project .env was loaded")
    if facts["any_llm_key"]:
        problems.append("an LLM key is present although none was provided")
    if facts["awake_enabled"]:
        problems.append("the keep-awake service is enabled")
    if SENTINEL in out or SENTINEL in err:
        problems.append("a secret from the project .env was printed")
    result["ok"] = not problems
    if problems:
        result["error"] = "; ".join(problems)
    return result


def run(python: str, root: Path, app_dir: Path | None, timeout: float, check_app_env: bool) -> dict:
    work = Path(tempfile.mkdtemp(prefix="excp-smoke-"))
    try:
        project = make_fake_flutter_project(work)
        if app_dir is None:
            app_dir = work / "app_data"
            app_dir.mkdir()
            check_app_env = True
        if check_app_env:
            (app_dir / ".env").write_text(f"{APP_MARKER}=loaded\n", encoding="utf-8")
        env = server_env(root, app_dir)
        checks = [check_isolation(python, project, env, timeout)]
        if check_app_env:
            iso = checks[0]
            if iso.get("app_marker") != "loaded" and iso.get("ok"):
                iso["ok"] = False
                iso["error"] = "the ARTEMIS app-dir .env was not loaded"
        for name in SERVER_MODULES:
            checks.append(check_server(name, python, project, env, timeout))
        return {
            "ok": all(c["ok"] for c in checks),
            "python": python,
            "root": str(root),
            "checks": checks,
        }
    finally:
        if check_app_env and app_dir is not None and app_dir.parent != work:
            marker = app_dir / ".env"
            try:
                if marker.read_text(encoding="utf-8").strip() == f"{APP_MARKER}=loaded":
                    marker.unlink()
            except OSError:
                pass
        shutil.rmtree(work, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--python", default=sys.executable, help="interpreter of the ARTEMIS venv")
    parser.add_argument("--root", type=Path, default=default_root(), help="ARTEMIS source root")
    parser.add_argument("--app-dir", type=Path, default=None, help="ARTEMIS_APP_DIR to use")
    parser.add_argument("--timeout", type=float, default=120.0, help="seconds per step")
    parser.add_argument("--json", action="store_true", help="print a JSON report")
    args = parser.parse_args(argv)

    report = run(args.python, args.root.resolve(), args.app_dir, args.timeout, False)
    if args.json:
        slim = dict(report)
        print(json.dumps(slim, indent=2))
    else:
        for check in report["checks"]:
            status = "PASS" if check["ok"] else "FAIL"
            extra = f" - {check['error']}" if check.get("error") else ""
            print(f"{status}  {check['check']}{extra}")
        print("RESULT:", "PASS" if report["ok"] else "FAIL")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
