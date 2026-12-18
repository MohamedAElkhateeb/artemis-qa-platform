# Performance report (stage 21) — separate, only when authorized

rules-version: 1

The performance report is a separate deliverable. It never changes a QA verdict, never appears in the
QA report, and never causes an extra API call or device command (hard rule 12).

## When

Only after the user asked for it for this run. The name of who authorized it is passed to the script
and printed in the report.

## How

```
build_perf_report.py $QA_DIR --authorized-by "<who>" [--app <app>]
```

- Reads only the captures the run already made (`evidence/*/api.json`, field `ms`).
- Writes `$QA_DIR/perf/perf.json` (`schemas/perf.schema.json`) and `perf-report.html`. The QA report
  scripts never read `perf/` (tested).

## Classes (per call)

| Class | Response time |
|---|---|
| FAST | ≤ 2000 ms |
| MEDIUM | > 2000 ms and ≤ 5000 ms |
| SLOW | > 5000 ms |
| NOT MEASURED | the capture has no timing |

Per endpoint (method + host + path without the query): calls, timed calls, min / median / max and the
class of the slowest call, with the captures it came from.

**Navigation time and screen load time are NOT MEASURED**: the run has no reliable timing source for
them, and none is estimated from screenshots or tool latency.

## Reading it

- A SLOW call is a finding for the Backend team to look at, not a FAIL. If a requirement states a
  response-time limit, that requirement is tested in the QA run like any other rule, with its own
  evidence — not through this report.
- One run's timings depend on the network, the device and the server load at that moment; say so
  when presenting them, and compare runs only with that caveat.

## Changelog

| Date | Version | Change |
|---|---|---|
| 2026-12-10 | 1 | First version (M14). |
