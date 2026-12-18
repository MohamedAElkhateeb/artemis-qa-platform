# Requirements analysis, conflicts, discrepancies, change detection (stage 10)

rules-version: 1

The analysis turns the indexed, approved statements into a reliable basis for test cases. It never
adds a requirement, never chooses between sources, and never turns observed behavior into an expected
result.

## Source responsibilities

`SKILL.md` "Source responsibilities" decides which source owns which question (User Flow: sequence and
navigation; Business Logic: rules and outcomes; decisions: overrides within their wording; API docs:
the contract; code and observations: the implementation only). Apply it per statement.

## Procedure, per feature

1. Load only the feature's statements: `index_sources.py --lookup <IDs> --defined-only`, then Read
   the printed line ranges (T1, T19). Load the decisions that cite them (`--lookup` shows `cites`).
2. For each requirement note: the approved source, the decisions that update it (a later decision on
   the same topic replaces an earlier one, only within what it states), and the readiness state
   (`readiness_check.py`).
3. **Conflicts.** User Flow and Business Logic (or two documents of the same type) making
   incompatible claims about the same requirement → a row in `<package>/conflicts.md`
   (`templates/conflicts.md`) with both claims quoted by ID, status `open`. Silence is not a
   conflict. Never resolve by document order, by recency of the file or by what the code does; only
   an approved product decision, cited by its ID, resolves a CF. Until then every requirement in it is
   CONFLICTING and its test cases are BLOCKED.
4. **Discrepancies.** Code, API or device behavior that differs from an approved requirement → a row
   in `<package>/discrepancies.md` (`templates/discrepancies.md`) with evidence. The approved
   requirement stays the expected result; the discrepancy goes to triage (`triage.md`) and, after
   execution, to the report. Never "update" a requirement to match the implementation.
5. Missing or ambiguous items → `open-questions.md`, one focused question each (N7).

## Change detection (T2, N5)

The analysis is reused until its inputs change.

- After an analysis: `changes.py snapshot [--app <app>]` writes `<package>/index/manifest.json`:
  file, section and statement hashes of all sources and catalogs, plus the analyzer, index and Core
  rules and template versions.
- Before the next one: rebuild the index, then `changes.py diff`:
  - exit 0 → nothing changed; reuse the previous analysis.
  - **FULL re-analysis** when there is no manifest or the analyzer, index, rules or template versions
    changed.
  - otherwise it lists the requirements added / changed / removed and `re-analyze <TC>` lines: test
    cases whose own text changed, or that cite a changed requirement (directly or through a decision
    that cites it). Re-analyze only those; everything else keeps its result.
- A changed statement also makes its approval OUTDATED (new hash); the readiness gate shows it.
- Exit 2 = stale index or bad input; rebuild the index first.

## Changelog

| Date | Version | Change |
|---|---|---|
| 2026-12-10 | 1 | First version (M10 / M10b). |
