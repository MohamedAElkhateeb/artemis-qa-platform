# Reporting: QA report, final report, Postman handoff (stages 19, 20)

rules-version: 1

Reports are built by scripts from `results.json` and the evidence only (hard rule 10, T13). Never
write or patch report HTML by hand; a validation finding is fixed in the data, then the scripts run
again. Performance never appears here (`11-performance.md`).

## Fixed order — each step must pass before the next

| # | Command | Output | Must |
|---|---|---|---|
| 1 | `append_result.py $QA_DIR check` | entry check | exit 0 |
| 2 | `render_report.py $QA_DIR/results.json $QA_DIR/report` | `summary.html`, one HTML per suite, `validation.json` | exit 0 (no ERROR) |
| 3 | `build_final_report.py $QA_DIR [--app <app>]` | `<name_prefix>_Final_QA_Report_<ENV>_<date>.html` | exit 0 |
| 4 | `build_postman.py $QA_DIR [--app <app>]` | `$QA_DIR/Postman/<ENV>_Failed_Requests.postman_collection.json` + `README.md` | exit 0 |

- `render_report.py` validates everything: statuses, FAIL record fields, evidence files (exist, not
  empty, real images, duplicates), cited API calls present in a linked capture with the same status,
  defect links, the run block. Its verdict line and exit code are enough (T14); details are in
  `validation.json`.
- `build_final_report.py --map` prints which case owns each screenshot and API call without writing
  anything (T15). Each screenshot and call appears once, under its primary owner.
- The report folder can always be regenerated from `results.json` + evidence (T16).

## Postman handoff

- A file for the Backend team to read. **Never send the requests** (hard rule 11).
- It contains the failed calls with their kept headers (secrets already redacted by the capture
  adapter). The builder refuses a run whose environment host is production or not an environment
  of the profile.
- Endpoints in the profile's `safety.no_send` list carry their **DO NOT SEND** message.

## What the report must show

- Cycle blockers first, then per suite: totals per status, coverage and pass rate, every FAIL with its
  defect, owner, severity, expected (quoted, with its requirement ID) and actual, and the evidence.
- BLOCKED / NOT RUN / NOT TESTED with their reasons. Server-side changes made by the run. Limitations.
- A test that was not executed is NOT RUN or BLOCKED, never PASS.

## Changelog

| Date | Version | Change |
|---|---|---|
| 2026-12-10 | 1 | First version (M13). |
