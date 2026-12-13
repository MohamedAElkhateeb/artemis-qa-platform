# Changelog — artemis-setup

## 1.0.1 — 2026-12-13

Fix release. The ARTEMIS pin is unchanged (`artemis-excp-1.0.0`, commit `7114736`), so
`/artemis-setup:update` has nothing to install; only the plugin files change.

- **`/artemis-setup:verify` command fixed.** The skill ran `artemis_setup.py verify --json`, which the
  script rejects (`error: unrecognized arguments: --json`): `--json` is a global option and must
  come before the subcommand. The skill now runs `artemis_setup.py --json verify`, which keeps
  `matches_plugin_pin` in the output.
- **New unit tests (`SkillCommandLines`, 2 tests, 20 in total):** every `artemis_setup.py` command
  line in `skills/*/SKILL.md`, with and without its optional flags, and every flag in a skill's
  `argument-hint`, must be accepted by the real argument parser (handlers stubbed; nothing is
  installed). A regression test checks that `verify --json` stays invalid and `--json verify`
  valid. With the 1.0.0 skill text the new test fails on exactly this line.
- `docs/E2E-TEST.md`: results of the two 30/30 runs of 2026-12-13 (local monorepo, and a fresh
  clone of the published Azure repository).

Validated: unit tests 20/20; isolated E2E 30/30 against tag `artemis-excp-1.0.0`; strict validation
(marketplace and both plugins); repository gate.
Not run: the slash command in an interactive Claude Code session; a colleague machine; any device.

## 1.0.0 — 2026-12-13 (tag `artemis-setup-1.0.0`)

First version, published from the artemis-platform monorepo (PR 2395); never published from the
former standalone `artemis-setup` repository.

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
