# Isolated end-to-end test

`tests/e2e_isolated.py` runs the real `claude` CLI, `git` and `uv` against a
temporary install root and a temporary Claude config. The real `~/.claude.json`
MCP servers must stay identical, and the script checks this. No device is used.

```
cd plugins/artemis-setup
python tests/e2e_isolated.py --artemis-repo <scratch clone of the artemis-platform monorepo> ^
    --commit-a <release commit> --work <empty dir outside temp> --json-out e2e.json
```

The script creates two local tags (`custom-e2e-a`, `custom-e2e-b`) and a throwaway
branch in the given clone, and deletes them at the end. It never pushes.

It checks 30 things (26 before the monorepo; the monorepo layout adds: a pin whose
`components/artemis` tree does not match is refused and leaves nothing behind (2 checks),
verify checks the ARTEMIS source tree, and the installed checkout shows no changes in
`git status` including untracked files, which is what the QA plugin's device gate reads):

**Conflict handling**
- prerequisites;
- a foreign registration is detected;
- the plan shows the conflict;
- install without approval refuses and changes nothing.

**Release integrity**
- a tag whose commit does not match the pin is refused, leaving nothing behind;
- install with `--replace-foreign` succeeds;
- unrelated servers are preserved;
- the registrations are correct and device-safe;
- the checkout is byte-exact;
- the foreign entry is backed up.

**Idempotency**
- a second install reuses everything.

**Verification**
- full verify, including the three smoke checks.

**Update and rollback**
- update to a second release;
- the previous release is kept;
- a repeated update is a no-op;
- rollback works;
- verify after rollback passes.

**Uninstall**
- removes ours and restores the foreign entry;
- deletes the releases and keeps the data dir.

**Real config**
- the real config is unchanged.

## Results

| Date | ARTEMIS commit | Machine | Result |
|---|---|---|---|
| 2026-12-13 | `fc6278065faf` (local, unpublished) | Windows 11 Pro 26300, Smart App Control on, Store CPython 3.13.14, uv 0.13.9 | **26/26 PASS** |
| 2026-12-13 | `7114736` (tag `artemis-excp-1.0.0`, local artemis-platform monorepo before publication) | same | **30/30 PASS** |
| 2026-12-13 | `7114736` (tag `artemis-excp-1.0.0`, fresh clone of the published Azure artemis-platform `main`, PR 2395 merge `dddb863`) | same | **30/30 PASS** |

The first runs found three bugs, all fixed before the passing run:

1. **CRLF checkout.** Git for Windows' `core.autocrlf=true` checked `uv.lock` out
   with CRLF, so the hash pin could never match. The clone now uses
   `core.autocrlf=false`, and the pin is the hash of the committed blob.
2. **Leftover clone.** A refused clone was not fully deleted, because git object
   files are read-only on Windows.
3. **Uninstall.** The same read-only problem would have broken `uninstall`.
   `remove_tree()` now handles both.
