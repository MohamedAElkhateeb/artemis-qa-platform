# Validation report — artemis-platform monorepo (local, 2026-12-13)

Environment: Windows 11 Pro, Smart App Control on, Microsoft Store Python 3.13.14, git 2.56,
uv, Claude Code 2.1.346. **No Android device attached** (`adb devices -l` empty), no real LLM key,
no Production access. Everything ran on the maintainer's machine against the local monorepo;
nothing was published.

`components/artemis` is byte-identical to the Reviewer-approved artemis merge `d890187a`
(tree `1a58a98`), and `plugins/artemis-flutter-qa` to its 1.0.0 release `9e42ea3`, so component
results also hold for those sources.

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | ARTEMIS full unit suite (`tests/unit tests/tools packages/artemis-client/tests`, Python 3.13), re-run on an idle machine (CPU 6 %, nothing else running) | **PASS** | 2564 passed, 0 failed, 9 skipped, 8 deselected by upstream's default marker filter (`android`, `e2e`, `integration`, `cloud`, `manual`); 178.8 s. An earlier run under load had one timing failure in `test_mcp_stdio_handshake_immediate_input` (6-second limit) |
| 1b | ruff check / format (648 files) | PASS | `All checks passed!`, `648 files already formatted` |
| 2 | ARTEMIS smoke: both MCP servers, no LLM key, project `.env` ignored, keep-awake off | PASS | `env-isolation`, `mcp:artemis`, `mcp:artemis-adb` PASS |
| 3a | ARTEMIS component gate (`excp/scripts/check_forbidden_paths.py` on `d890187a` vs Google base `351ca84`) | PASS | `RESULT: PASS (0 problem(s))` |
| 3b | Repository gate `tools/check_monorepo.py` (forbidden files, secrets, personal paths, commit messages, licenses vs upstream, marketplace, pin) | PASS | 0 problems; 7 allowed hits listed (5 synthetic test values, 2 reviewed doc lines) |
| 4 | artemis-setup unit tests | PASS | 18/18 (incl. "pin matches this repository") |
| 4b | Strict validation: marketplace, artemis-setup, artemis-flutter-qa | PASS | 3× `Validation passed` |
| 5 | artemis-setup isolated E2E (real claude/git/uv, temporary config and install root): install, conflict handling, release integrity (wrong commit, wrong ARTEMIS tree), idempotency, verify + smoke, update, rollback, uninstall/restore, real `~/.claude.json` unchanged | PASS | 30/30 |
| 6 | artemis-flutter-qa unit tests | PASS | 193/193 `OK` |
| 7 | Golden diff of the QA report scripts (monorepo copy) vs the approved M0 reference, both historical runs | PASS | 9/9: identical file list (17), byte-identical outputs, deterministic re-run |
| 8 | QA report and Postman reproducibility: DO-NOT-SEND warning from the profile, production / unknown host refused | PASS | G4, G5, G6 ×3 in the golden run |
| 9 | Marketplace install from a **local path** in an isolated config: add, install both plugins, list | PASS | integration steps 1–7 |
| 10 | Cross-component integration (isolated config): installed setup plugin + shipped pin installs `artemis-excp-1.0.0` from a clone carrying the tag; verify (commit, ARTEMIS tree, uv.lock, registrations, 3 smoke checks); `claude mcp list` → `artemis` and `artemis-adb` **Connected**; every `artemis-adb` tool the QA plugin uses is served; QA `device_gate.artemis_info` reads the installed ARTEMIS commit, clean tree and adbutils; uninstall; real config unchanged | PASS | 21/21 |
| 10b | Tag/pin agreement: annotated `artemis-excp-1.0.0` → `7114736`, whose `components/artemis` has all 833 paths of `d890187a` (identical modes and blobs); setup's `clone_release()` over `file://` with `--depth 1` accepts the shipped pin (HEAD, tree, `uv.lock` hash, clean `git status`) and refuses a wrong commit, a wrong tree and a wrong lock hash, leaving nothing behind | PASS | shallow clone of 1 commit |
| 11 | Existing functionality preserved | PASS | QA plugin tree identical to 1.0.0 and its 193 tests + golden diff pass; ARTEMIS tree identical to the reviewed release; setup behaviour identical except the source (E2E) |

## Post-merge validation from Azure (2026-12-13)

After PR 2395 merged (merge `dddb863`) and the three tags were pushed, everything above was re-run
on a fresh clone of the Azure `main`, same machine and environment, no device.

| # | Check | Result | Evidence |
|---|---|---|---|
| A1 | Clone of Azure `main` = `dddb863`; tags `artemis-excp-1.0.0` → `7114736`, `artemis-setup-1.0.0` → `d7ca15d`, `artemis-flutter-qa-1.0.0` → `d7ca15d` | PASS | `git rev-parse` |
| A2 | Repository gate | PASS | 0 problems, 7 allowed and listed |
| A3 | Strict validation: marketplace, artemis-setup, artemis-flutter-qa | PASS | 3× `Validation passed` |
| A4 | ARTEMIS full unit suite | PASS | 2564 passed, 9 skipped, 8 deselected, 178.8 s |
| A5 | ARTEMIS smoke; ARTEMIS component gate | PASS | `env-isolation`, `mcp:artemis`, `mcp:artemis-adb`; `RESULT: PASS (0 problem(s))` |
| A6 | artemis-setup unit tests; artemis-flutter-qa unit tests | PASS | 18/18; 193/193 `OK` |
| A7 | Golden diff of the QA report scripts | PASS | 9/9 |
| A8 | artemis-setup isolated E2E | PASS | 30/30 |
| A9 | **Marketplace from the Azure URL** in an isolated config: add, install both plugins, setup with the shipped pin downloads tag `artemis-excp-1.0.0` from the Azure `artemis-platform`, verify (commit, ARTEMIS tree, `uv.lock`, registrations, 3 smoke checks), `claude mcp list` → `artemis` and `artemis-adb` connected, QA device gate reads the installed commit, uninstall, real config unchanged | PASS | 22/22 |

Then the former repositories `artemis`, `artemis-setup` and `artemis-flutter-qa` were deleted
(`docs/MIGRATION.md`).

## Not run

| Item | Status | Why |
|---|---|---|
| Marketplace add / plugin install from the Azure `artemis-platform` URL | done after publication | A9 above |
| Setup install from the Azure tag `artemis-excp-1.0.0` | done after publication | A9 above |
| The slash commands (`/artemis-setup:…`, `/artemis-flutter-qa:flutter-qa`) in an interactive Claude Code session | NOT RUN | the scripts were run directly; skill text is checked by tests from artemis-setup 1.0.1 on |
| Restore of a deleted repository from the Azure DevOps recycle bin | NOT RUN | no permission to read the recycle bin (HTTP 403) |
| QA plugin driving a real device through ARTEMIS (`/artemis-flutter-qa:flutter-qa` device gate, screenshot) | NOT RUN | no device connected; device tests are a separate phase |
| Colleague acceptance (`docs/COLLEAGUE-ACCEPTANCE-CHECKLIST.md`, 15 items) | NOT RUN | needs a colleague's machine |
| Clean machine without the maintainer's caches | NOT RUN | |
| Python 3.12 run of the ARTEMIS suite in the monorepo | NOT RUN | the 3.12 results of the identical tree are in `components/artemis/excp/release.json` |
| macOS / Linux | NOT RUN | not supported |
