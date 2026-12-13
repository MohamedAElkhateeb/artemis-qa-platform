# Conflicts

Requirement conflicts (CF-IDs): two approved-or-candidate sources make incompatible claims about one
requirement. `readiness_check.py` reads this table; every requirement it names is CONFLICTING until
the conflict is resolved by an approved (READY) product decision.

- **CF-ID**: `CF-01`, `CF-02`, … never reused.
- **Requirement IDs**: the statement IDs involved, comma-separated.
- **Claims**: what each source says, with its ID. No opinion on which one is right.
- **Status**: `open` or `resolved`.
- **Resolved by**: for `resolved`, the decision statement ID that settles it. Never resolve by
  document order or by guessing.

| CF-ID | Requirement IDs | Claims | Status | Resolved by |
|---|---|---|---|---|
