# Changelog — EXCP ARTEMIS distribution

## excp-1.0.0 — unreleased (prepared 2026-12-13)

This is the first company release.

- **Upstream base:** google/artemis `351ca8422f7b5b54e80a9c1ce03a222e02415b6b`.
- **EXCP-0001:** dynamic per-command device selection; `list_devices` and
  `select_device` tools; unauthorized and offline devices are never used; cloud
  mode is unchanged.
- **EXCP-0002:** LLM credentials are optional unless `ARTEMIS_REQUIRE_LLM` is
  set. A missing key no longer makes `mobile_diagnose` report `blocked`.
- **EXCP-0003:** settings read dotenv files only from the ARTEMIS install/config
  location, never from the caller's working directory.
- **Added:**
  - `NOTICE-EXCP.md`;
  - `excp/` (README, MAINTAINING, CHANGELOG, release.json, patch documents);
  - `excp/scripts/smoke_mcp.py` and `excp/scripts/check_forbidden_paths.py`;
  - `excp/ci/azure-pipelines.yml` (not registered);
  - company tests in `tests/unit/excp/`.
