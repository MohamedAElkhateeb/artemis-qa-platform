# Changelog — artemis-setup

## 1.0.0 — unreleased (prepared 2026-12-13)

First version.

- **Commands:** `/artemis-setup:check`, `setup`, `verify`, `update`, `rollback`
  and `uninstall`.
- **`scripts/artemis_setup.py`:** a standard-library CLI with `check`, `plan`,
  `install`, `register`, `verify`, `update`, `rollback` and `uninstall`.
- **Release pin:** `excp-1.0.0`, upstream base `351ca84`, patches EXCP-0001
  to EXCP-0003. The commit stays `PENDING-PUBLICATION` until the ARTEMIS
  release is merged and tagged.
- **Install method:**
  - uses a system Python only (Smart App Control safe);
  - runs `uv sync --locked --no-dev` into a per-release `.venv`;
  - verifies the commit SHA and the `uv.lock` SHA-256.
- **Registration:** user-scope `artemis` and `artemis-adb` via
  `claude mcp add-json`, with a safe environment
  (`ARTEMIS_KEEP_DEVICE_AWAKE=false`, `ARTEMIS_HELPER_AUTO_INSTALL=false`, a
  private `ARTEMIS_APP_DIR`). A registration the plugin did not create is
  replaced only with explicit approval, and is backed up first.
- **Verify:** device-free checks.
