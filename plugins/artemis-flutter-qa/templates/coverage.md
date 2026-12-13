# Coverage decisions

Requirements that no test case covers on purpose. `trace_index.py` reads this table; a requirement
with no test case and no row here is a GAP. Every column is mandatory — a row without a reason or
without who decided is rejected.

- **Decision**: `not-covered` (accepted gap), `covered-elsewhere` (name where), `out-of-scope` (this
  release or this QA scope).
- Only the user (or the person they name) decides; Claude proposes, never records a decision alone.

| Requirement ID | Decision | Reason | Decided by | Date |
|---|---|---|---|---|
