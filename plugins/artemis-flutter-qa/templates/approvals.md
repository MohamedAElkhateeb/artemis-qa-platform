# Approvals

Gate 2 record of this project: the only place where approvals live. `readiness_check.py` reads it.

- Add a row only after the approver explicitly approved **that statement**. Never infer an approval
  from a document's own "approved" line, a meeting summary or a test case.
- **One statement ID per row.** "all", a range (`X-01..X-05`) or a list in one row is rejected.
- **Statement ID**: an ID the source index defines (`index_sources.py --lookup <ID> --defined-only`).
- **Source**: the profile source id that defines it.
- **Scope**: `requirement` (may give expected results) or `steps-only` (steps and preconditions only;
  the statement stays not READY for expected results).
- **Approver**: role and name of the person who approved.
- **Date**: `YYYY-MM-DD`.
- **Hash**: the 12-character statement hash at approval time (`readiness_check.py hash <ID>`). When
  the statement text changes, the hash no longer matches and the approval is OUTDATED.
- Never delete a row; a newer row for the same ID (later date) supersedes it.

| Statement ID | Source | Scope | Approver | Date | Hash | Note |
|---|---|---|---|---|---|---|
