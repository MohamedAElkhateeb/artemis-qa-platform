# ARTEMIS-CUSTOM-0003 — ARTEMIS never loads the caller's `.env`

| Field | Value |
|---|---|
| Patch id | ARTEMIS-CUSTOM-0003 |
| Former id | EXCP-0003 |
| Upstream base | `351ca8422f7b5b54e80a9c1ce03a222e02415b6b` |
| Status | Included in `excp-1.0.0` |
| Upstream candidate | Yes — security fix |

## Problem

`artemis/config/settings.py` declared `model_config = {"env_file": ".env"}`.
pydantic-settings resolves a relative path against the process working
directory. Claude Code starts MCP servers from the project the user has open,
which is often a Flutter app with its own `.env`.

That project's `GEMINI_API_KEY`, `GOOGLE_API_KEY` and `OCR_API_KEY` were loaded into
ARTEMIS settings. With an OCR key present, `mobile_get_device_state(hierarchy)`
sends screenshots to Google Cloud Vision.

`artemis/sdk/agent.py` also called a bare `load_dotenv()`. When run
interactively, that searches the working directory.

## Change

- `Settings.model_config["env_file"]` is now a tuple of **absolute** paths, in
  increasing priority:
  - the global app dir `.env`;
  - the canonical ARTEMIS env file (`get_env_file()`: `ARTEMIS_APP_DIR/.env`, or
    the source root `.env` for a source checkout).
- `artemis/sdk/agent.py` loads `get_env_file()` explicitly.

The `artemis-setup` plugin sets `ARTEMIS_APP_DIR` to its own data directory. The
only `.env` an installed ARTEMIS reads is therefore
`%LOCALAPPDATA%\artemis-setup\data\.env`, which the plugin never creates.

`artemis/config/core/engine.py` (`CascadingConfigEngine`) also loads a cwd `.env`.
It is not imported anywhere in this release, so it is unchanged and is documented
here as a known dormant path. Re-check it on every upstream sync.

## Files

| File | Change |
|---|---|
| `artemis/config/settings.py` | absolute `env_file` tuple, modification notice |
| `artemis/sdk/agent.py` | explicit dotenv path, modification notice |
| `tests/unit/custom/test_custom_0003_env_isolation.py` | new custom tests |

## Tests

`tests/unit/custom/test_custom_0003_env_isolation.py` starts a fresh interpreter in a
temporary Flutter project whose `.env` contains sentinel secrets, and checks that:

- none of those secrets are loaded or printed;
- ARTEMIS's own app-dir `.env` is loaded;
- the settings use only absolute dotenv paths;
- the SDK agent no longer calls a bare `load_dotenv()`.

All four tests fail on the unpatched upstream base, which was verified on 2026-12-13.
`artemis_custom/scripts/smoke_mcp.py` repeats the isolation check against both running MCP
servers.
