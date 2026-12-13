# Documentation drafts and approval (stages 8, 9 — Gate 2)

rules-version: 1

When the readiness gate shows a document type MISSING or unapproved for a feature, Claude may draft
the missing statements so a human can approve them. A draft is a proposal, never a requirement.

## Scope and inputs (N3)

- One feature and one document type per draft: `<package>/drafts/<feature>-<kind>.md`, from
  `templates/draft.md`. Only after the user asked for that feature's draft.
- Read only that feature's slices: `index_sources.py --lookup` for its IDs, the code paths of its
  screens, the parsed API evidence of its calls, and its device evidence. Never the whole project.
- Never edit an original document or an existing catalog. Never fill a gap with what "usually" happens.

## Statement classes

Every row has one class and the sources that class needs (`draft_lint.py` checks them):

| Class | Meaning | Required source |
|---|---|---|
| CONFIRMED | restates an approved, READY requirement | `req:<ID>` (READY in the readiness gate) |
| OBSERVED (code) | what the code does | `code:<path>:<line>` |
| OBSERVED (API) | what the backend returned | `api:<METHOD> <path>` or an evidence reference |
| OBSERVED (device) | what the app showed on the device | `device:<evidence>` |
| INFERRED | Claude's reading of several facts | the facts it rests on **and** `q:<Q-ID>` |
| UNKNOWN | nothing says what should happen | `q:<Q-ID>` |
| CONFLICT | sources disagree | `cf:<CF-ID>` in `conflicts.md` |
| NEEDS PRODUCT DECISION | only Product can decide | `q:<Q-ID>` |

OBSERVED describes the current implementation. It may guide steps and preconditions; it becomes an
expected result only after the approver confirms that the observed behavior is intended (an approval
row for that ID). INFERRED, UNKNOWN, CONFLICT and NEEDS PRODUCT DECISION rows are questions: they go to
`open-questions.md` (`templates/open-questions.md`) and are never approved as they are.

## Review and approval (Gate 2)

1. `draft_lint.py [--app <app>]` must be clean (exit 0) before the draft is shown for review.
2. Register the draft as a source in the profile (`[sources] docs`, its `kind`, an `id_patterns`
   entry for its statement IDs, `status_hint = "unknown"`), rebuild the index.
3. Present the rows by class, a feature at a time. Ask the open questions one by one (N7).
4. The approver approves **by statement ID**. Record one row per ID in `approvals.md`, with the hash
   from `readiness_check.py hash <ID>`. A general "approved" covers only the CONFIRMED rows plus the IDs
   the approver names — nothing else; a row for "all", a range or a list is rejected.
5. Never set `status: approved` in a draft (lint rejects it). Approval lives only in `approvals.md`.
6. Re-run `draft_lint.py`, then `readiness_check.py check`. A changed row changes its hash; its
   approval becomes OUTDATED and must be given again.

## Changelog

| Date | Version | Change |
|---|---|---|
| 2026-12-10 | 1 | First version (M9). |
