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

"""ARTEMIS-CUSTOM-0002: LLM credentials are optional for device observation and ADB tools."""

from pydantic import SecretStr
import pytest

from artemis.config import settings
from artemis.core.diagnostics.probes.credentials_probe import (
    LLMCredentialsProbe,
    llm_credentials_required,
)
from artemis.core.diagnostics.readiness import base_verdict
from artemis.core.diagnostics.schema import ProbeCategory, ProbeResult, ProbeStatus
from mcp_server.tools import diagnose

_KEY_FIELDS = (
    "GOOGLE_API_KEY",
    "GEMINI_API_KEY",
    "GCP_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPEN_ROUTER_API_KEY",
    "XAI_API_KEY",
    "OCR_API_KEY",
    "VISION_API_KEY",
)
_ENV_PROVIDERS = (
    "DEEPSEEK_API_KEY",
    "GROQ_API_KEY",
    "OPENAI_BASE_URL",
    "OLLAMA_BASE_URL",
    "VLLM_BASE_URL",
    "VERTEX_AI_PROJECT",
)
FAKE_KEY = "AIzaEXCPFAKEKEY0000000000000000000000"


@pytest.fixture
def no_llm(monkeypatch):
    for field in _KEY_FIELDS:
        monkeypatch.setattr(settings, field, None, raising=False)
        monkeypatch.delenv(field, raising=False)
    for name in _ENV_PROVIDERS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("ARTEMIS_REQUIRE_LLM", raising=False)


def _adb(status: ProbeStatus) -> ProbeResult:
    return ProbeResult(
        id="android_adb",
        category=ProbeCategory.DEVICE,
        title="Android ADB",
        status=status,
        is_blocker=True,
        summary="adb",
        description="adb",
    )


@pytest.mark.parametrize("value", ["", "false", "0", "no", "off", "maybe"])
def test_llm_not_required_by_default(monkeypatch, value):
    monkeypatch.setenv("ARTEMIS_REQUIRE_LLM", value)
    assert llm_credentials_required() is False


@pytest.mark.parametrize("value", ["1", "true", "TRUE", " yes ", "on"])
def test_llm_required_when_opted_in(monkeypatch, value):
    monkeypatch.setenv("ARTEMIS_REQUIRE_LLM", value)
    assert llm_credentials_required() is True


@pytest.mark.asyncio
async def test_no_llm_credentials_is_optional_and_ready(no_llm):
    result = await LLMCredentialsProbe().probe()
    assert result.status is ProbeStatus.PASS
    assert result.is_blocker is False
    assert result.summary == "Not Configured (Optional)"
    assert "mobile_run_task" in result.description
    assert result.metadata["configured_count"] == 0
    assert result.metadata["required"] is False
    assert base_verdict([result, _adb(ProbeStatus.PASS)]) == "ready"


@pytest.mark.asyncio
async def test_no_llm_credentials_blocks_when_required(no_llm, monkeypatch):
    monkeypatch.setenv("ARTEMIS_REQUIRE_LLM", "true")
    result = await LLMCredentialsProbe().probe()
    assert result.status is ProbeStatus.FAIL
    assert result.is_blocker is True
    assert result.summary == "Key Missing"
    assert base_verdict([result, _adb(ProbeStatus.PASS)]) == "blocked"


@pytest.mark.asyncio
async def test_valid_llm_credentials_are_reported_active(no_llm, monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", SecretStr(FAKE_KEY))
    result = await LLMCredentialsProbe().probe()
    assert result.status is ProbeStatus.PASS
    assert result.summary == "Active (Gemini)"
    assert result.is_blocker is False
    assert FAKE_KEY not in result.description
    # The diagnose tool must never surface the raw key.
    rendered = repr(diagnose._render_check(result)) + repr(diagnose._scrub(result.metadata))
    assert FAKE_KEY not in rendered


@pytest.mark.asyncio
async def test_missing_required_adb_dependency_still_blocks(no_llm):
    llm = await LLMCredentialsProbe().probe()
    assert base_verdict([llm, _adb(ProbeStatus.FAIL)]) == "blocked"


def test_invalid_optional_llm_key_degrades_but_does_not_block(no_llm):
    results = [_adb(ProbeStatus.PASS)]
    creds = [{"provider": "google", "label": "Gemini", "valid": False, "message": "bad"}]
    verdict = diagnose._verdict(
        results, requested_device=None, credentials=creds, device_probe=None
    )
    assert verdict == "degraded"
    steps, _ = diagnose._credential_verification_steps(creds, None)
    assert steps[0].startswith("[OPTIONAL] Gemini API key (google)")


def test_invalid_llm_key_blocks_when_required(no_llm, monkeypatch):
    monkeypatch.setenv("ARTEMIS_REQUIRE_LLM", "true")
    results = [_adb(ProbeStatus.PASS)]
    creds = [{"provider": "google", "label": "Gemini", "valid": False, "message": "bad"}]
    verdict = diagnose._verdict(
        results, requested_device=None, credentials=creds, device_probe=None
    )
    assert verdict == "blocked"
    steps, _ = diagnose._credential_verification_steps(creds, None)
    assert steps[0].startswith("[REQUIRED] Gemini API key (google)")
