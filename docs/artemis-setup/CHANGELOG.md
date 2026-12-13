# Changelog — artemis-setup

## 1.0.0 — unreleased (prepared 2026-12-13, monorepo)

First version. Never published from the standalone `artemis-setup` repository; it is first
published from the artemis-platform monorepo.

- **Monorepo source (2026-12-13):** the pin (`artemis-release.json`, schema 2) points at the
  artemis-platform repository, tag `artemis-excp-1.0.0`, commit `7114736`, with
  `subdir: components/artemis` and `subdir_tree` `1a58a98` (= tree of the reviewed artemis merge
  `d890187a`, PR 2391). Install refuses a checkout whose `components/artemis` tree differs; the
  venv, `PYTHONPATH` and smoke test use `components/artemis`; `verify` re-checks the tree.
  Marketplace id is now `artemis-setup@artemis-platform`. New unit tests: subdir handling, the
  plan registers the subdir venv, and the pin matches this repository. The isolated E2E checks
  the tree refusal and that the installed checkout is clean for the QA device gate
  (30 checks). Setup keeps its completion marker out of `git status` (`.git/info/exclude`).

- **Commands:** `/artemis-setup:check`, `setup`, `verify`, `update`, `rollback`
  and `uninstall`.
- **`scripts/artemis_setup.py`:** a standard-library CLI with `check`, `plan`,
  `install`, `register`, `verify`, `update`, `rollback` and `uninstall`.
- **Release pin:** `excp-1.0.0`, upstream base `351ca84`, patches EXCP-0001
  to EXCP-0003 (merged by PR 2391 as `d890187a`).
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
