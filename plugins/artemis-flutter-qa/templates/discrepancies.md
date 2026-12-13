# Discrepancies

Differences between an approved requirement and what the code, the API or the device actually does.
A discrepancy is a finding to triage (`references/triage.md`), never a new expected result: the
approved requirement stays the expected result until Product changes it.

- **DS-ID**: `DS-01`, `DS-02`, … never reused.
- **Requirement ID**: the approved statement (READY).
- **Expected**: what the approved statement says, quoted.
- **Actual**: what was observed, with its kind (code / API / device).
- **Evidence**: `code:<path>:<line>`, an API evidence reference or a screenshot path.
- **Owner**: an owner from `references/statuses.md` section 4, decided by triage.
- **Status**: `open`, `reported` (with the defect ID) or `closed` (with the reason).

| DS-ID | Requirement ID | Expected | Actual | Evidence | Owner | Status |
|---|---|---|---|---|---|---|
