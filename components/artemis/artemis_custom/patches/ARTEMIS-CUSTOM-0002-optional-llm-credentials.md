# ARTEMIS-CUSTOM-0002 — LLM credentials are optional

| Field | Value |
|---|---|
| Patch id | ARTEMIS-CUSTOM-0002 |
| Former id | EXCP-0002 |
| Upstream base | `351ca8422f7b5b54e80a9c1ce03a222e02415b6b` |
| Status | Included in `excp-1.0.0` |
| Upstream candidate | Possibly — upstream treats an LLM key as mandatory by design |

## Problem

This distribution uses ARTEMIS only as a device observation and automation layer:

- `mobile_get_device_state`;
- `mobile_diagnose`;
- the `artemis-adb` tools.

Claude is the test brain, so no LLM key is used or wanted. Upstream's
`LLMCredentialsProbe` was always a blocker. A machine without a Gemini key
therefore always reported verdict `blocked` and told the user to add a key, even
though every tool this distribution uses works without one.

## Change

A new environment switch, `ARTEMIS_REQUIRE_LLM`, defaults to false. The values
`1`, `true`, `yes` and `on` enable it.

| Situation | Upstream | Custom default | `ARTEMIS_REQUIRE_LLM=true` |
|---|---|---|---|
| No LLM key | FAIL, blocker → `blocked` | PASS "Not Configured (Optional)", not a blocker | FAIL, blocker → `blocked` |
| Valid key | PASS | PASS (not a blocker) | PASS (blocker) |
| `verify_credentials` finds the primary key invalid | `blocked`, `[REQUIRED]` | `degraded`, `[OPTIONAL]` | `blocked`, `[REQUIRED]` |
| All checks pass, no key | "Use mobile_run_task…" | "Ready for device observation and the artemis-adb tools; mobile_run_task is unavailable" | upstream text |

Required dependencies keep blocking exactly as before: ADB, the Python runtime,
config and the accessibility helper. Only the LLM credential changes category.

## Files

| File | Change |
|---|---|
| `artemis/core/diagnostics/probes/credentials_probe.py` | `llm_credentials_required()`, optional result, `required` metadata, modification notice |
| `mcp_server/tools/diagnose.py` | verdict and step tagging honour the switch; ready message; modification notice |
| `tests/unit/core/test_diagnostics.py` | structure test covers both modes |
| `tests/unit/mcp/test_diagnose_tool.py` | invalid-primary-key test sets the switch |
| `tests/unit/custom/test_custom_0002_optional_llm.py` | new custom tests |

## Tests

`tests/unit/custom/test_custom_0002_optional_llm.py` covers:

- the switch values;
- no LLM credentials → ready;
- the switch set and no key → blocked;
- a valid key → active, and the raw key is never rendered by the diagnose tool;
- a missing required ADB dependency → still blocked;
- an invalid optional key → degraded / `[OPTIONAL]`;
- an invalid required key → blocked / `[REQUIRED]`.

`tests/unit/custom/test_custom_smoke_mcp.py` starts both MCP servers with every LLM
variable removed and checks their tool lists.

## Not changed

`mobile_run_task` still needs an LLM key and fails without one. The plugin rules
forbid calling it.
