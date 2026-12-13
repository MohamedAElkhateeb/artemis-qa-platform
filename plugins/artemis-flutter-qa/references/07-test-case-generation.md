# Test-case generation (stage 11)

rules-version: 1

Skipped for an existing catalog registered read-only in the profile (it is reviewed at stage 12
instead). Otherwise Claude writes one catalog file per feature (N6) in `<package>/<catalog.dir>/`,
from `templates/catalog-feature.md`, with the fields of `schemas/catalog.schema.json`.

## Rules

- **Only READY or clearly identified requirements.** Each case names the requirement IDs it checks
  (`Requirements`) and the approved IDs its expected result comes from (`Expected Sources`, a subset).
- **Expected results come only from approved statements.** Observed content (code, API, device, an
  `observed` source, a draft row that is not approved) may shape `Steps`, `Preconditions` and
  `Steps Sources`; it never appears in `Expected Result` or `Expected Sources`. Code references in an
  expected result are rejected by the lint.
- **Status** follows the readiness gate: `ready` only when every expected source is READY; `blocked`
  otherwise; `proposed` for an idea with no approved source (never executed, listed for the user).
- **Stable IDs** `<catalog.id_prefix>-TC-NNN`: never renumbered or reused. A case that is no longer
  wanted keeps its ID, status `proposed`, and a note.
- **Mutation** is declared on every case (`none` or the change it makes); Gate 4 approves it.
- One observable outcome per expected result, written so a screenshot or the API evidence can prove
  it. Use the app's own UI words for labels and messages, quoted as they appear.
- Cover per requirement: the main path, each rule branch the statement names, and each error the
  statement names. Do not invent branches the requirement does not name; ask (`open-questions.md`).

## Incremental generation (N6)

- Generate one feature at a time, using `index_sources.py --lookup` for its statements only.
- After a source change, `changes.py diff` lists the requirements that changed; regenerate or review
  only the cases that cite them. Unchanged cases are not rewritten.

## Check

```
catalog_lint.py [--app <app>]            # every file in <package>/<catalog.dir>/
```

Exit 0 = clean. Then `readiness_check.py check` must agree with each case's status. Register the
generated files as a catalog source in the profile (`[sources] catalogs`) and rebuild the index so the
readiness gate and traceability see them.

## Changelog

| Date | Version | Change |
|---|---|---|
| 2026-12-10 | 1 | First version (M11). |
