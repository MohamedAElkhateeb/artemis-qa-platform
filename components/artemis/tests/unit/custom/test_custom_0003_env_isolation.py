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


"""ARTEMIS-CUSTOM-0003: ARTEMIS never loads the caller's working-directory .env."""

import json
import os
from pathlib import Path
import subprocess
import sys

from artemis.config.settings import Settings

ROOT = Path(__file__).resolve().parents[3]
SENTINEL = "EXCP_TEST_SENTINEL_FLUTTER_SECRET_91c2"
APP_OCR = "EXCP_TEST_APPDIR_OCR_VALUE_5d1e"

_CRED_VARS = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "GCP_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPEN_ROUTER_API_KEY",
    "XAI_API_KEY",
    "OCR_API_KEY",
    "VISION_API_KEY",
    "API_KEY",
)

_PROBE = """
import json, os
from artemis.config import settings
from artemis.config.paths import get_env_file
g = settings.get_api_key("google")
o = settings.get_api_key("ocr")
print(json.dumps({
    "google": g.get_secret_value() if g else None,
    "ocr": o.get_secret_value() if o else None,
    "env_google": os.environ.get("GOOGLE_API_KEY"),
    "env_file": str(get_env_file()),
}))
"""


def _run_probe(cwd: Path, app_dir: Path, code: str = _PROBE) -> tuple[dict, str]:
    env = {k: v for k, v in os.environ.items() if k not in _CRED_VARS}
    env.update(
        {
            "PYTHONPATH": str(ROOT),
            "ARTEMIS_APP_DIR": str(app_dir),
            "ARTEMIS_KEEP_DEVICE_AWAKE": "false",
            "PYTHONIOENCODING": "utf-8",
        }
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
    )
    assert proc.returncode == 0, proc.stderr[-2000:]
    line = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")][-1]
    return json.loads(line), proc.stdout + proc.stderr


def _flutter_project(tmp_path: Path) -> Path:
    project = tmp_path / "flutter_app"
    project.mkdir()
    (project / "pubspec.yaml").write_text("name: flutter_app\n", encoding="utf-8")
    (project / ".env").write_text(
        f"GEMINI_API_KEY={SENTINEL}\nGOOGLE_API_KEY={SENTINEL}\nOCR_API_KEY={SENTINEL}\n",
        encoding="utf-8",
    )
    return project


def test_settings_env_files_are_absolute():
    env_files = Settings.model_config["env_file"]
    assert isinstance(env_files, tuple) and env_files
    assert all(Path(p).is_absolute() for p in env_files)
    assert ".env" not in env_files


def test_flutter_project_env_is_not_loaded(tmp_path):
    project = _flutter_project(tmp_path)
    app_dir = tmp_path / "artemis_data"
    app_dir.mkdir()
    facts, output = _run_probe(project, app_dir)
    assert facts["google"] is None
    assert facts["ocr"] is None
    assert facts["env_google"] is None
    assert SENTINEL not in output


def test_artemis_own_config_is_loaded(tmp_path):
    project = _flutter_project(tmp_path)
    app_dir = tmp_path / "artemis_data"
    app_dir.mkdir()
    (app_dir / ".env").write_text(f"OCR_API_KEY={APP_OCR}\n", encoding="utf-8")
    facts, output = _run_probe(project, app_dir)
    assert Path(facts["env_file"]) == app_dir / ".env"
    assert facts["ocr"] == APP_OCR
    assert facts["google"] is None
    assert SENTINEL not in output


def test_sdk_agent_does_not_search_the_cwd():
    source = (ROOT / "artemis" / "sdk" / "agent.py").read_text(encoding="utf-8")
    assert ("load_dotenv()" in source) is False, "bare load_dotenv() searches the cwd"
    assert "load_dotenv(dotenv_path=get_env_file())" in source
