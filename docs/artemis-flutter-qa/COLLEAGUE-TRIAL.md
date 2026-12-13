> **Superseded (2026-12-13):** this document comes from the former standalone `artemis-flutter-qa` repository.
> Install from the single `artemis-platform` marketplace instead: see `docs/INSTALL.md` at the
> repository root. Kept for history; the original text follows unchanged.

# ARTEMIS Flutter QA — Colleague Trial Checklist

A hands-on trial on **your own** Flutter project: from installation to your first QA report. Work
top to bottom. For every step write the result (PASS / FAIL / SKIPPED + a note) in the last column;
a step you did not actually do is **NOT RUN**, never PASS. Send the filled table back to the plugin
maintainer.

Background and full explanations: `COLLEAGUE-QUICKSTART.md` (section letters are given per step).
`<skill>` = the installed plugin folder (`installPath` from `claude plugin list --json`), `<package>` = `.qa` (or `.qa/<app>`; then add `--app <app>`
to every script command), `<runs.dir>` = the run folder of your profile (e.g. `qa`). All commands run
from your project root.

## Before you start (have these ready)

- [ ] A Flutter project in a git repository, with a **test** build installed on one Android device or
      emulator, and that build logs HTTP through **PrettyDioLogger** to logcat.
- [ ] The list of backend hosts, and someone who can say which are test environments and which are
      **production**.
- [ ] Requirement documents (Business Logic, optionally User Flow / decisions) with statement IDs,
      and a test-case catalog whose cases cite those IDs — or time to let Claude draft them.
- [ ] A person who may approve requirement statements (for the trial: 1–3 statements are enough).
- [ ] A test account on the test environment (you type credentials on the device yourself or keep
      them in environment variables; never in files or the chat).
- [ ] The ARTEMIS build and its install location (`<ARTEMIS_DIR>`).

Safety for the whole trial: never point the app at production; choose trial cases **without
mutations** (create / edit / cancel / delete) and never anything involving payment.

## Part 1 — Installation

| # | Action | Expected result | How you know it passed | Result |
|---|---|---|---|---|
| 1 | `git ls-remote https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa` | the `refs/heads/main` line, no prompt you cannot answer | exit 0 (if it fails, see `INSTALL.md`, "Access") | |
| 2 | `python --version` | 3.11 or newer | version printed ≥ 3.11 | |
| 3 | `git --version`; in your project `git rev-parse --is-inside-work-tree` | git present; `true` | both commands succeed | |
| 4 | `adb version`; `adb devices -l` | adb found on PATH; your device listed in state `device` | exactly the device you will test, state `device` | |
| 5 | `claude --version`; `claude plugin --help` | Claude Code installed with plugin support | both succeed | |
| 6 | `claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa`, then `claude plugin install artemis-flutter-qa@artemis-flutter-qa`, then `claude plugin list --json` (quickstart B.2) | `artemis-flutter-qa@artemis-flutter-qa`, version `1.0.0`, enabled | note its `installPath` = `<skill>`; `<skill>/skills/flutter-qa/SKILL.md` exists | |
| 7 | Self-test **before** creating a profile: `python -I -B -X utf8 -m unittest discover -s "<skill>/tests"` | `Ran 193 tests …` then `OK` | last line `OK` (skips only if git is missing) | |
| 8 | Register the two MCP servers with your `<ARTEMIS_DIR>` / `<PYTHON>` (quickstart B.4), then `claude mcp list` | `artemis` and `artemis-adb` listed and connected | both connected | |
| 9 | In Claude Code: `/mcp` | both servers connected | no failed server | |
| 10 | Ask Claude: *"Run mobile_diagnose."* | verdict `ready` or `degraded` | verdict shown; LLM-key findings ignored | |
| 11 | Restart Claude Code in your project root, type `/` | `artemis-flutter-qa:flutter-qa` in the list | entry visible | |
| 12 | Send `/artemis-flutter-qa:flutter-qa Onboard this project.` | Claude answers following the skill (talks about discovery / the profile) | Claude refers to the skill's stages; it does not start device actions | |

## Part 2 — Project onboarding

| # | Action | Expected result | How you know it passed | Result |
|---|---|---|---|---|
| 13 | Discovery: `python -I -B -X utf8 <skill>/scripts/discover_project.py --root . --out <package>/index/discovery.json --md <package>/index/discovery.md` | summary line `apps …, docs …, catalog candidates …` and a `QUESTION:` about hosts | both files exist; `discovery.md` shows your app id and the capture adapter candidate `pretty_dio` | |
| 14 | Answer the host question (which hosts are test, which production, which ignored) | answer recorded by you, not guessed | you can name every candidate host's class | |
| 15 | Copy `<skill>/templates/project.toml` to `<package>/project.toml` and fill it (quickstart C.3) | profile with your app id, environments, **production_hosts**, `runs.dir`, `capture.adapter = "pretty_dio"`, `report.name_prefix` | file saved; no secrets or phone numbers in it | |
| 16 | `python -I -B -X utf8 <skill>/scripts/qa_profile.py check` | `PROFILE OK: … (schema 1, app <id>, environments <names>)` | exit 0 (if a test host is "classified as production", list the exact production API host, not its parent domain — quickstart C.3) | |
| 17 | For each host: `python -I -B -X utf8 <skill>/scripts/qa_profile.py host <host>` | test hosts `ENV:<name>`; production `PRODUCTION` (exit 4); CMS etc. `IGNORED`; anything else `UNKNOWN` (exit 3) | the table matches the answer of step 14 | |
| 18 | Make `<runs.dir>` git-ignored in your repo (your decision), then `git check-ignore -v <runs.dir>/x` | the ignore rule is printed | non-empty output, exit 0 | |
| 19 | Register your documents (`[sources] docs`, with `id_patterns`) and your catalog (`[sources] catalogs`, `read_only = true`) — quickstart C.4 / C.5; re-run step 16 | `PROFILE OK` | exit 0 | |
| 20 | `python -I -B -X utf8 <skill>/scripts/index_sources.py --out <package>/index/sources.json` | one line per source: `doc <id>: N file(s), N sections, N IDs`; `catalog <id>: … N IDs` | exit 0; **every source has IDs > 0** | |
| 21 | `python -I -B -X utf8 <skill>/scripts/index_sources.py --index <package>/index/sources.json --lookup <one of your IDs> --defined-only` | `<ID>: <source> <file>:<lines> "<section>" …` | the printed lines are where the ID is really defined | |
| 22 | `python -I -B -X utf8 <skill>/scripts/readiness_check.py check` | on a new project: exit 1, every case BLOCKED (no approvals yet); questions listed | `<package>/readiness/readiness-report.md` exists | |
| 23 | Self-test again (step 7 command) now that a profile exists | `Ran 193 tests …` then `OK` | last line `OK`. A failure of `test_no_project_specific_terms` names a distinctive value of your profile found in the plugin: report it (quickstart B.3) — FAIL of this step | |
| 24 | Pick 1–3 trial cases **without mutations**. Get their requirement IDs approved by the approver: `python -I -B -X utf8 <skill>/scripts/readiness_check.py hash <ID> …`; add one row per ID to `<package>/approvals.md` (from `<skill>/templates/approvals.md`) | rows with Statement ID, Source, `requirement`, approver, date, hash | file saved; one ID per row | |
| 25 | `python -I -B -X utf8 <skill>/scripts/readiness_check.py check --tc <TC-1> [--tc <TC-2>]` | `READY` for the chosen cases | exit 0 | |
| 26 | (Optional) `python -I -B -X utf8 <skill>/scripts/trace_index.py --catalog <catalog id>` | `trace.json` and `coverage-report.md` under `<package>/review/` | report written (exit 1 just means gaps to review) | |
| 27 | Existing catalog review: `python -I -B -X utf8 <skill>/scripts/catalog_lint.py --existing <catalog id>` | `catalog <id> (read-only): N cases; …` | N equals the number of cases in your catalog | |

## Part 3 — First test run (ask Claude; it runs the commands)

Start: `/artemis-flutter-qa:flutter-qa Run the READY test cases <TC-1> … of catalog <catalog id> on the test build installed on my device.`

| # | Action | Expected result | How you know it passed | Result |
|---|---|---|---|---|
| 28 | Gate 4: Claude lists the scope (only READY cases) and the mutations | the list shows your trial cases and **no mutation** | you approve it explicitly | |
| 29 | Device gate: `device_gate.py full --method c --qa-dir <runs.dir>/_staging` (or method a) | `DEVICE OK: <serial> (<model>) - … Saved <runs.dir>/_staging/device_state.json.` | exit 0; serial is your device | |
| 30 | ENV-CHECK: `collect_api_log.py start --qa-dir <runs.dir>/_staging`, app opened, `collect_api_log.py stop ENV-CHECK --qa-dir <runs.dir>/_staging` | a summary with at least one call to your **test** host | `<runs.dir>/_staging/evidence/ENV-CHECK/api.json` exists; no STOP / UNKNOWN HOST line | |
| 31 | `init_run.py create` (plus `--env-approved <env>` only if that environment needs approval and you approved it) | `Environment: <env> \| API host(s): …`, `Run folder: <runs.dir>/run-<date>-<env>` | the folder exists with `run_env.json`, `device_state.json`, `evidence/ENV-CHECK/` | |
| 32 | Claude writes `scope.md` in the run folder and records pre-run checks with `append_result.py <QA_DIR> preflight …` | `saved preflight PRE-… -> …results.json …` per check | build version, environment and device checks recorded; any FAIL is discussed with you before going on | |
| 33 | Execute the trial cases (Claude: quick device check, `collect_api_log.py start`, steps via `artemis-adb`, screenshots, `collect_api_log.py stop <TC-ID>`, decision) | per case: screenshots and `api.json` under `<QA_DIR>/evidence/<TC-ID>/`; a status from the list in quickstart D.6 | each case has evidence files and an entry saved with `saved scenario <TC-ID> …` | |
| 34 | Check a verdict yourself: open a screenshot and `python -I -B -X utf8 <skill>/scripts/api_query.py <QA_DIR>/evidence/<TC-ID>` | the screen and the calls support the recorded status | you agree with the verdict (if not, note why) | |
| 35 | `python -I -B -X utf8 <skill>/scripts/append_result.py <QA_DIR> check` | `…results.json: every entry is valid` | exit 0 | |
| 36 | `python -I -B -X utf8 <skill>/scripts/render_report.py <QA_DIR>/results.json <QA_DIR>/report` | `VALIDATION: PASSED - 0 error(s), N warning(s)` | `report/summary.html` opens in a browser and shows your cases | |
| 37 | `python -I -B -X utf8 <skill>/scripts/build_final_report.py <QA_DIR>` | `…/<name_prefix>_Final_QA_Report_<ENV>_<date>.html: … PASSED` | **your first QA report**: the HTML opens and matches the results | |
| 38 | `python -I -B -X utf8 <skill>/scripts/build_postman.py <QA_DIR>` | `…/Postman/<ENV>_Failed_Requests.postman_collection.json: N requests …` (0 when nothing failed) | file and `Postman/README.md` exist; you did **not** send any request | |
| 39 | (Optional, only if you want it) `python -I -B -X utf8 <skill>/scripts/build_perf_report.py <QA_DIR> --authorized-by "<your name>"` | `N calls, N endpoints: FAST …, MEDIUM …, SLOW …, NOT MEASURED …` | `perf/perf-report.html` exists; the QA report does not mention performance | |
| 40 | `python -I -B -X utf8 <skill>/scripts/cleanup_run.py` (dry run) | `would remove …` or `nothing to clean`, and `git safety: <runs.dir>/ is ignored and nothing under it is tracked` | no `GIT SAFETY:` problem line; exit 0 | |
| 41 | `git status --porcelain <runs.dir>` | empty | no run data visible to git | |
| 42 | (Optional) Usage: `python -I -B -X utf8 <skill>/scripts/usage_report.py <session>.jsonl --out usage.json` (quickstart E) | `main session: requests=…`, `subagents (N files): …` | numbers printed; file written | |

## Part 4 — Safety checks to observe (no extra action needed)

| # | What to confirm during the trial | Result |
|---|---|---|
| 43 | Claude never called `mobile_run_task`, never asked for an LLM key, never used `adb shell input` | |
| 44 | Claude asked before every decision that was yours (hosts, scope, environment approval, approvals) | |
| 45 | No password, token or Authorization header appears in `results.json`, `api.json`, the reports or the Postman file | |
| 46 | No file of your original documents or catalog was changed (`git status` shows only `.qa/` and your intended edits), and nothing was written into `<skill>` | |

## Feedback to send back

- The filled tables above.
- Any step that failed: the exact command, its full output and exit code.
- Anything in the quickstart that was unclear or did not match what you saw.
- Your environment: OS, Python version, Claude Code version, plugin version (`claude plugin list`), ARTEMIS build, device / emulator model.
