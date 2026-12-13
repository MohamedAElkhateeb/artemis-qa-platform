# Readiness gate (stages 6, 7 — Gate 1)

rules-version: 1

A test case may run only when every document type it needs is READY. Readiness is computed by a
script from the source index, the approvals record and the conflict log — never estimated by reading
documents. Unrelated requirements and document types never block a test case.

## Inputs (project package)

| File | Holds | Template |
|---|---|---|
| `index/sources.json` | section and ID index; must be current (each source hash is re-checked) | built by `index_sources.py` |
| `approvals.md` | Gate 2 approvals, one statement ID per row, with scope, approver, date, hash | `templates/approvals.md` |
| `conflicts.md` | CF-IDs, the requirement IDs involved, open / resolved and the resolving decision | `templates/conflicts.md` |
| `readiness.toml` | extra placeholder markers; per-test-case `needs`; NOT APPLICABLE with a written reason | `templates/readiness.toml`, keys in `schemas/readiness.schema.json` |

Approvals live **only** in `approvals.md` (D23). A document's own "Status: approved" line, a meeting
note, a test case or a previous report is not an approval. Rows are added only after the approver
explicitly approved that statement; `readiness_check.py hash <ID>` prints the hash to record.

## States (per requirement, per document type)

Checked in this order; the first that applies wins.

| State | When |
|---|---|
| MISSING | the ID is cited but defined in no registered source; or the test case needs a document type and cites no statement of it; or no source of that type is registered |
| CONFLICTING | the ID is in an open CF; or its CF is resolved by a decision that is not READY; or it is defined in more than one place |
| PARTIAL | the statement contains a placeholder (`TBD`, `TBC`, `TODO`, `to be decided`, `to be confirmed`, `to be defined`, plus the project's `partial_markers`) — even when approved |
| OUTDATED/UNKNOWN APPROVAL | no `requirement`-scope approval row; or the latest row's hash differs from the current statement hash (outdated); a `steps-only` approval and an `observed` source end here |
| READY | approved with `requirement` scope, hash current, no placeholder, no open conflict |
| NOT APPLICABLE | `readiness.toml` says the test case does not need that type, with a written reason; never for a type whose IDs it cites |

`observed` content (code, device walk-through) may guide steps and preconditions; it never becomes
an expected result, so it never makes a statement READY.

## What a test case needs

- The document types of the requirement IDs it cites (its statement block in the catalog: the heading
  section, the table row or the list item).
- The **product decisions that cite those IDs** (`via`), because a decision updates or overrides the
  requirement it names.
- Any extra types listed in `readiness.toml [needs]` (for example a navigation check that cites only
  a rule needs `user_flow`).
- A test case that cites no requirement ID is BLOCKED: no approved source, no expected result.

READY = every needed type is READY or NOT APPLICABLE. Otherwise BLOCKED, with one reason per type.

## Running it

```
readiness_check.py check [--app <app>] [--catalog <id> ...] [--tc <id> ...] [--out-dir <dir>]
```

- `--catalog` selects the scope (for example one feature catalog, or several); `--tc` narrows further.
- Writes `readiness.json` and `readiness-report.md` (default `<package>/readiness/`), deterministic.
- Exit 0 = all selected test cases READY; 1 = some BLOCKED; 2 = an input problem (stale index,
  invalid approval row, unknown key, missing reason) — nothing is written; fix the input.
- Re-run after every approval, conflict resolution or source change (rebuild the index first).

## Gap report and questions (stage 7, N7)

The report lists one focused question per blocking item, ordered by how many test cases need the
answer ("needed by"), with the number it fully unblocks on its own ("alone"). Present the questions
in that order, a few at a time, and only with the test cases each one affects — never the whole
project at once. Never answer a question yourself, never mark an item approved, and never resolve a
conflict by document order. An answer becomes an approval row, a CF resolution, a document change by
its owner, or a NOT APPLICABLE reason — then re-run the check.

Only BLOCKED test cases wait. Work may continue on the READY ones.

## Changelog

| Date | Version | Change |
|---|---|---|
| 2026-12-10 | 1 | First version (M8). |
