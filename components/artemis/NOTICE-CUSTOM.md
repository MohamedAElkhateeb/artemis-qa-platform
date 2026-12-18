# NOTICE — Custom ARTEMIS distribution

This directory is a **modified copy** of ARTEMIS by Google LLC
(<https://github.com/google/artemis>), licensed under the Apache License,
Version 2.0. The modifications are maintained by Mohamed A. Elkhateeb
(<https://github.com/MohamedAElkhateeb/artemis-qa-platform>).

Copyright of the original work: Google LLC. Copyright of the custom changes listed
below: Copyright (c) Mohamed A. Elkhateeb. The custom changes are licensed under the
same Apache License, Version 2.0 as the original work.

## Upstream

| | |
|---|---|
| Project | ARTEMIS — Google LLC |
| Source | <https://github.com/google/artemis> |
| Base commit | `351ca8422f7b5b54e80a9c1ce03a222e02415b6b` (reachable in this repository's history) |
| Licence | Apache License 2.0 — see [`LICENSE`](LICENSE), unchanged |

Upstream history is preserved in full. All custom changes are separate commits on top of
the upstream base, each carrying a `Company-Patch: EXCP-000N` trailer.
The patches are now identified as `ARTEMIS-CUSTOM-000N` (`EXCP-0001` is `ARTEMIS-CUSTOM-0001`,
and so on); commit messages and trailers in the history keep the original identifiers.

## Third-party notices (unchanged)

- `third_party/mobile_use/` — mobile-use by Minitap (minitap-ai/mobile-use 3.6.3),
  Apache License 2.0. See [`third_party/mobile_use/LICENSE`](third_party/mobile_use/LICENSE)
  and [`third_party/mobile_use/NOTICE`](third_party/mobile_use/NOTICE).
- Python dependencies are pinned in `uv.lock`. They keep their own licences. Some
  are MPL-2.0 (for example `certifi`, `orjson`), which is file-level copyleft. They
  are installed unmodified from PyPI and not vendored here.

## Modified by Mohamed A. Elkhateeb (Apache-2.0 §4(b))

Each modified upstream file carries a prominent "Modified by Mohamed A. Elkhateeb" notice under
its original Google header.

| Patch | Summary | Files |
|---|---|---|
| ARTEMIS-CUSTOM-0001 | Dynamic per-command device selection; `list_devices` / `select_device` tools | `artemis/mcp/adb_server.py`, `artemis/core/diagnostics/device_smoke.py`, `tests/fixtures/action_surfaces/adb_server_manifest.json` |
| ARTEMIS-CUSTOM-0002 | LLM credentials optional unless `ARTEMIS_REQUIRE_LLM` is set | `artemis/core/diagnostics/probes/credentials_probe.py`, `mcp_server/tools/diagnose.py`, `tests/unit/core/test_diagnostics.py`, `tests/unit/mcp/test_diagnose_tool.py` |
| ARTEMIS-CUSTOM-0003 | Never load the caller's working-directory `.env` | `artemis/config/settings.py`, `artemis/sdk/agent.py` |
| ARTEMIS-CUSTOM-0004 | Optional compact output for `get_ui_hierarchy` (default unchanged) | `artemis/mcp/adb_server.py`, `tests/fixtures/action_surfaces/adb_server_manifest.json` |

Full details: [`artemis_custom/patches/`](artemis_custom/patches/).

## Files added by Mohamed A. Elkhateeb

- `NOTICE-CUSTOM.md` (this file);
- everything under `artemis_custom/`;
- `artemis/mcp/compact_hierarchy.py`;
- `tests/unit/custom/`;
- `tests/unit/mcp/test_adb_server_device_selection.py`.

These carry a custom Apache-2.0 header (`Copyright (c) Mohamed A. Elkhateeb` followed by the
Apache License 2.0 notice) in source files, or are documentation.

## No warranty

As stated in the Apache License 2.0, §7 and §8, the software is provided "AS IS",
without warranties or conditions of any kind. Google LLC has not reviewed or
endorsed these modifications.
