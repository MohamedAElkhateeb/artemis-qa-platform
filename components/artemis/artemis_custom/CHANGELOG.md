# Changelog — Custom ARTEMIS distribution

## custom-1.1.0 — 2026-12-18

Tag `artemis-custom-1.1.0`. Not yet run on a device; see `release.json` → `tests`.

- **ARTEMIS-CUSTOM-0004:** `artemis-adb get_ui_hierarchy` takes an optional `compact` flag. With
  `compact=true` it returns one text line per element that has text, content-desc, hint,
  resource-id or a state flag, with the same pixel bounds and an index into the full list: about
  a tenth of the size. Without it, the output is unchanged.
- Added `artemis/mcp/compact_hierarchy.py` and `tests/unit/custom/test_custom_0004_compact_hierarchy.py`.

## custom-1.0.1 — 2026-12-17

Attribution release. No behaviour of ARTEMIS or its MCP servers changed from `excp-1.0.0`.

- Custom patches renamed `ARTEMIS-CUSTOM-0001..0003` (formerly `EXCP-0001..0003`); each patch document
  records its former id. The folder `excp/` is now `artemis_custom/`.
- Attribution: changed upstream files carry "Modified by Mohamed A. Elkhateeb"; new custom files carry
  `Copyright (c) Mohamed A. Elkhateeb` with the Apache-2.0 notice. The notice file is now
  `NOTICE-CUSTOM.md` (formerly `NOTICE-EXCP.md`), without the internal-use and pending-legal notes.
- `tests/unit/excp/` is now `tests/unit/custom/`. Releases are named `custom-X.Y.Z`, tag
  `artemis-custom-X.Y.Z`.
- `scripts/check_forbidden_paths.py`: looks for the new notice file, notice and header.

## excp-1.0.0 — unreleased (prepared 2026-12-13)

This is the first company release.

- **Upstream base:** google/artemis `351ca8422f7b5b54e80a9c1ce03a222e02415b6b`.
- **ARTEMIS-CUSTOM-0001:** dynamic per-command device selection; `list_devices` and
  `select_device` tools; unauthorized and offline devices are never used; cloud
  mode is unchanged.
- **ARTEMIS-CUSTOM-0002:** LLM credentials are optional unless `ARTEMIS_REQUIRE_LLM` is
  set. A missing key no longer makes `mobile_diagnose` report `blocked`.
- **ARTEMIS-CUSTOM-0003:** settings read dotenv files only from the ARTEMIS install/config
  location, never from the caller's working directory.
- **Added:**
  - `NOTICE-EXCP.md`;
  - `excp/` (README, MAINTAINING, CHANGELOG, release.json, patch documents);
  - `excp/scripts/smoke_mcp.py` and `excp/scripts/check_forbidden_paths.py`;
  - `excp/ci/azure-pipelines.yml` (not registered);
  - company tests in `tests/unit/excp/`.
