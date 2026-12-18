# Execution: scope, loop, evidence, persistence, resume (stages 14–18 — Gate 4)

rules-version: 1

Only READY test cases from an approved catalog and review (Gate 3) are executed. Device rules,
tools and the device gate: `02-artemis-tools.md`. Statuses and FAIL fields: `statuses.md`.
Owners and severity: `triage.md`.

## 1. Scope and mutations (Gate 4, once per run — T3)

1. Build the list: the user's chosen scope (catalogs / test cases), only READY cases
   (`readiness_check.py check --catalog … --tc …`). BLOCKED cases are listed with their reason, not run.
2. List every mutation the list implies (create / edit / cancel / delete), the data it touches, and
   whether it can be undone. Payment is never in scope (hard rule 4).
3. The user approves the scenario list and each mutation once. Write it to `<QA_DIR>/scope.md`
   (scenarios, approved mutations, who approved, date). Never run anything outside it; a new need
   (another mutation, another case) goes back to the user.

## 2. Run start

1. Profile check: `qa_profile.py check [--app <app>]` → OK. Production hosts present (fail-closed).
2. Device gate full check (`device_gate.py full --method {a|c} … --qa-dir <runs.dir>/_staging`).
3. ENV-CHECK capture: `collect_api_log.py start`, open the app's first screen, `collect_api_log.py
   stop ENV-CHECK` with `QA_DIR=<runs.dir>/_staging`.
4. `init_run.py create [--env-approved <env>]` → prints `QA_DIR`. It refuses production, an unknown
   host, an environment that needs approval without `--env-approved`, and a run folder that is not
   git-ignored. `--env-approved` only after the user approved that environment for this run.
5. Pre-run checks (build version via `dumpsys package <app id>`, account, environment) →
   `append_result.py $QA_DIR preflight --json …`.

## 3. Per scenario

1. `device_gate.py quick --qa-dir $QA_DIR` (fingerprint). Mismatch → full check; failure → STOP.
2. `collect_api_log.py start`.
3. Run the steps with the per-step loop (`02-artemis-tools.md`): observe (screenshot + compact hierarchy) →
   decide from the approved expected result → act through `artemis-adb` → let the UI settle →
   re-observe. Never assume a tool's "Success". Before an approved mutation: quick device check, then
   tap once.
4. Save evidence screenshots under `$QA_DIR/evidence/<TC-ID>/` for each important state and for every
   failure.
5. `collect_api_log.py stop <TC-ID>` → parsed `api.json` + `api.log` and the host check. Read only the
   summary; open a call with `api_query.py $QA_DIR/evidence/<TC-ID> --path … | --failed | --show N`
   (T7). Never read raw logcat.
6. Compare the screen **and** the API with the quoted expected result. Decide the status
   (`statuses.md`); on FAIL triage owner and severity (`triage.md`) and fill every FAIL field.
7. **Persist immediately** (T10): `append_result.py $QA_DIR scenario --json <entry>`. A rejected
   entry is fixed in the data, never forced. Defects: `append_result.py … defect`. Server-side changes
   made by an approved mutation: `… side_effect`.

## 4. Resume

- Everything needed is on disk: `scope.md`, `results.json`, `run_env.json`, `device_state.json`.
- After `/clear`, compaction, a device change or an MCP reconnect: device gate **full** check, then
  `init_run.py create --resume` only if the run folder must be re-announced; continue with the first
  scenario in `scope.md` that has no entry in `results.json`.
- Suggest `/clear` after about 8 scenarios (T11).

## 5. Stop conditions

Production or unknown host; device gate failure; the app shows a payment step that would need a
submit; an unapproved mutation is the only way forward; repeated tool errors after one
`mobile_diagnose` and two retries (T18). Record the scenario as BLOCKED with the reason and evidence.

## Changelog

| Date | Version | Change |
|---|---|---|
| 2026-12-10 | 1 | First version (M13). |
