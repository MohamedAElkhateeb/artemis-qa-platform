# NOTICE — EXCP internal distribution of ARTEMIS

This repository is a **modified copy** of ARTEMIS by Google LLC
(<https://github.com/google/artemis>), licensed under the Apache License,
Version 2.0. It is kept for internal use by ExProtectionProduects (EXCP).

> **Legal confirmation pending.** The copyright holder name used for EXCP
> changes ("ExProtectionProduects (EXCP)") and the licence chosen for them
> (Apache-2.0) must be confirmed by Legal/Engineering before this repository is
> published or shared. See `excp/README.md`, "Approvals".

## Upstream

| | |
|---|---|
| Project | ARTEMIS — Google LLC |
| Source | <https://github.com/google/artemis> |
| Base commit | `351ca8422f7b5b54e80a9c1ce03a222e02415b6b` (branch `upstream/main` in this repository) |
| Licence | Apache License 2.0 — see [`LICENSE`](LICENSE), unchanged |

Upstream history is preserved in full. Branch `upstream/main` is an unmodified
mirror of the upstream base. All EXCP changes are separate commits on top of it,
each carrying a `Company-Patch: EXCP-000N` trailer.

## Third-party notices (unchanged)

- `third_party/mobile_use/` — mobile-use by Minitap (minitap-ai/mobile-use 3.6.3),
  Apache License 2.0. See [`third_party/mobile_use/LICENSE`](third_party/mobile_use/LICENSE)
  and [`third_party/mobile_use/NOTICE`](third_party/mobile_use/NOTICE).
- Python dependencies are pinned in `uv.lock`. They keep their own licences. Some
  are MPL-2.0 (for example `certifi`, `orjson`), which is file-level copyleft. They
  are installed unmodified from PyPI and not vendored here.

## Modifications made by EXCP (Apache-2.0 §4(b))

Each modified upstream file carries a prominent "Modified by EXCP" notice under
its original Google header.

| Patch | Summary | Files |
|---|---|---|
| EXCP-0001 | Dynamic per-command device selection; `list_devices` / `select_device` tools | `artemis/mcp/adb_server.py`, `artemis/core/diagnostics/device_smoke.py`, `tests/fixtures/action_surfaces/adb_server_manifest.json` |
| EXCP-0002 | LLM credentials optional unless `ARTEMIS_REQUIRE_LLM` is set | `artemis/core/diagnostics/probes/credentials_probe.py`, `mcp_server/tools/diagnose.py`, `tests/unit/core/test_diagnostics.py`, `tests/unit/mcp/test_diagnose_tool.py` |
| EXCP-0003 | Never load the caller's working-directory `.env` | `artemis/config/settings.py`, `artemis/sdk/agent.py` |

Full details: [`excp/patches/`](excp/patches/).

## Files added by EXCP

- `NOTICE-EXCP.md` (this file);
- everything under `excp/`;
- `tests/unit/excp/`;
- `tests/unit/mcp/test_adb_server_device_selection.py`.

These carry an EXCP Apache-2.0 header (source files) or are documentation.

## No warranty

As stated in the Apache License 2.0, §7 and §8, the software is provided "AS IS",
without warranties or conditions of any kind. Google LLC has not reviewed or
endorsed these modifications.
