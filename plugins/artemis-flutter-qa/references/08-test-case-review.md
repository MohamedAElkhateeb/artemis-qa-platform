# Test-case review, traceability, coverage (stages 12, 13 — Gate 3)

rules-version: 1

The review runs on any catalog: a generated one (after `catalog_lint.py` is clean) or an existing one
registered read-only. An existing catalog is never edited; findings go into the review report and to
the user.

## Scope selection

Choose the scope with the user first: one feature catalog, several, or all.

```
trace_index.py [--app <app>] --catalog <id> [--catalog <id> ...] \
               --requirements-from <doc id> [--requirements-from <doc id> ...]
```

`--catalog` picks the catalogs (for example one feature, the other, or both). `--requirements-from`
picks the requirement sources that this scope must cover — normally the feature's own Business Logic
plus the cross-cutting rules. Without it, every `business_logic`, `user_flow` and `api` source counts.
Decisions are never coverage targets; they are checked through the requirements they cite.

## What it reports (N4)

From the source index only — no catalog or document is re-read:

| Item | Values |
|---|---|
| Test case class | TRACEABLE, UNTRACEABLE (cites no requirement ID), BROKEN REFERENCE (cites an undefined ID) |
| Test case readiness | READY / BLOCKED from the readiness gate (`04-readiness-gate.md`) |
| Requirement coverage | COVERED (with the test cases), EXPLAINED (a `coverage.md` decision), GAP |

Writes `trace.json` and `coverage-report.md` (default `<package>/review/`). Exit 0 = no gap, no
untraceable case, no broken reference; 1 = something to review; 2 = input problem.

## Review by Claude (stage 12)

For the cases the report shows, and for a sample of the TRACEABLE ones per requirement:

- The expected result comes from the cited approved statement and says what it says — no more.
  Generated catalogs: `catalog_lint.py`; existing catalogs: `catalog_lint.py --existing <id>`, a
  read-only report (expected fields that mention code are listed for review: they are often notes on
  the current implementation, not the expected result).
- The steps reach the state the statement describes; preconditions and test data are stated.
- Mutations are declared (Gate 4 needs them).
- Record each finding with the case ID and a reason; never fix an existing catalog yourself.

## Coverage decisions (stage 13)

A GAP is closed only by a test case that cites the requirement, or by a row in `<package>/coverage.md`
(`templates/coverage.md`): decision `not-covered`, `covered-elsewhere` or `out-of-scope`, **with a
reason and who decided** — a row without either is rejected. Claude proposes; the user decides.

## Gate 3

Present the summary, the gaps, the UNTRACEABLE and BROKEN cases and the review findings. The user
approves the catalog and its review for the chosen scope before Gate 4. Only READY test cases can be
put in a run's scope.

## Changelog

| Date | Version | Change |
|---|---|---|
| 2026-12-10 | 1 | First version (M12). |
