# Test cases: <feature>

Generated catalog for one feature (`<package>/<catalog.dir>/<feature>.md`). Fields:
`schemas/catalog.schema.json`; check with `catalog_lint.py`. IDs are stable: never renumber or reuse
one; a removed case keeps its ID with status `proposed` and a note.

- **Requirements**: the IDs the case checks. **Expected Sources**: the approved IDs its expected result
  comes from (a subset of Requirements). Observed content may guide Steps (`Steps Sources`), never the
  expected result.
- **Status**: `proposed` (no approved source yet; never executed), `blocked` (sources not READY),
  `ready` (every expected source READY in the readiness gate).
- **Mutation**: `none`, or what it changes (`create`, `edit`, `cancel`, `delete`) — approved at Gate 4.

### <PREFIX>-TC-001 — <title>

| Field | Value |
|---|---|
| Feature | <feature> |
| Type | rule |
| Priority | High |
| Requirements | <ID> |
| Preconditions | <state before step 1> |
| Test Data | - |
| Steps | 1. <action><br>2. <action> |
| Steps Sources | - |
| Expected Result | <observable outcome> [<ID>] |
| Expected Sources | <ID> |
| Mutation | none |
| Status | blocked |
| Notes | - |
