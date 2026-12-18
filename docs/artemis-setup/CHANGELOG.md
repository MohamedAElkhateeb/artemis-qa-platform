# Changelog — artemis-setup

## 1.0.5 — 2026-12-18

Simpler first setup. The installed ARTEMIS release is unchanged (`custom-1.1.0`).

- **Prerequisites:** `check` now lists a fix for each missing tool: a winget id (`Python.Python.3.13`,
  `astral-sh.uv`, `Git.Git`, `Google.PlatformTools`) or "add to PATH" for an `adb` that is installed
  but not on PATH (the Android SDK's `platform-tools`). The new `prepare` command applies only the
  items passed to it; `/artemis-setup:setup` asks the user once and passes the approved ones.
  Nothing is installed or changed without that yes.
- **No restart before installing:** a tool installed a moment ago, or not on PATH, is found in its
  usual folder (winget links, `%LOCALAPPDATA%\Programs\Python`, the Android SDK, Git's folder), so
  setup continues in the same session. One restart at the end loads ARTEMIS and the new PATH.
- **Progress:** `install` and `update` print one line per step, with the number of Python packages
  and the approximate download size worked out from `uv.lock` (173 packages, about 216 MB for
  `custom-1.1.0` on Windows x64), plus a "still running" line every 30 seconds while uv works. The
  lines and uv's own output go to `%LOCALAPPDATA%\artemis-setup\install.log`; the skill runs the
  install in the background and relays the steps.
- Adding to PATH keeps every existing entry as it was and only appends; an entry that is already
  there is not added twice.

Validated: unit tests (winget, PATH and the install log are simulated on Linux). Not yet run on
Windows.

## 1.0.4 — 2026-12-18

- **Pin:** installs ARTEMIS `custom-1.1.0` (tag `artemis-custom-1.1.0`, commit `8367803`, tree
  `2f0ba85`, same `uv.lock` hash). It adds ARTEMIS-CUSTOM-0004: `get_ui_hierarchy(compact=true)`, which
  artemis-qa 1.2.0 uses on every test step. `/artemis-setup:update` moves an existing install to it;
  `/artemis-setup:rollback` returns to the previous release.

Validated: unit tests and a clone of the release from GitHub. Not yet run on a device.

## 1.0.3 — 2026-12-17

- **Pin:** installs ARTEMIS `custom-1.0.1` (tag `artemis-custom-1.0.1`, commit `7d066ef`, tree
  `c12477c`, same `uv.lock` hash). It is the attribution release of `excp-1.0.0`: same code, with the
  current notices. `/artemis-setup:update` moves an existing install to it.
- `tests/e2e_isolated.py`: the throwaway marker is written to `artemis_custom/`; `excp/` no longer
  exists in the new release.
- Remaining "company release" wording now reads "custom release".

Validated: unit tests. The isolated E2E (Windows) has not been run against this release yet.

## 1.0.2 — 2026-12-15

Public release. The installed ARTEMIS release is unchanged (`artemis-excp-1.0.0`, ARTEMIS tree
`1a58a98`, same `uv.lock` hash); it is now downloaded from the public repository.

- **Pin (`artemis-release.json`):** `repository` is <https://github.com/MohamedAElkhateeb/artemis-qa-platform>; `commit` is
  `89a1a1931d6eab0ee13d0bb33d1f1b3ecf1cdae2`, the commit the tag `artemis-excp-1.0.0` points to in
  that repository; `provenance` names the same repository. No sign-in is needed.
- **Smoke test path:** `verify` runs `artemis_custom/scripts/smoke_mcp.py` when the installed release
  has it and falls back to `excp/scripts/smoke_mcp.py` (releases up to `excp-1.0.0`).
- **Ownership and license:** author Mohamed A. Elkhateeb; MIT license (`LICENSE` in the plugin);
  file headers updated; "company ARTEMIS release" reads "custom ARTEMIS release".
- `README.md`, `docs/TROUBLESHOOTING.md`: public install, no Azure DevOps access.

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
