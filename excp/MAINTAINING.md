# Maintaining the EXCP ARTEMIS distribution

## Branches and tags

| Ref | Content | Who changes it |
|---|---|---|
| `upstream/main` | Unmodified mirror of `google/artemis` `main` at the recorded base commit | Fast-forward only, during an upstream sync |
| `main` | Upstream + EXCP patches; what releases are cut from | Pull requests only (Reviewer Team approval) |
| `excp/<topic>` | Work branches | The author |
| `excp-X.Y.Z` | Annotated release tags on `main` | Release maintainer |

Rules:

- **No history rewrite, ever.** No force push, no rebase of `main` or
  `upstream/main`, no squash of upstream history.
- Every company change is its own commit with a `Company-Patch: EXCP-000N`
  trailer and a document in `excp/patches/`.
- Every upstream file a company commit modifies gets the notice below directly
  under the Google header (Apache-2.0 §4(b)):

  ```
  #
  # Modified by EXCP for the internal ARTEMIS distribution (EXCP-000N, YYYY-MM-DD):
  # <one line: what changed>
  # See excp/patches/EXCP-000N-<name>.md.
  ```

- New company source files start with the EXCP Apache-2.0 header (copy it from
  `excp/scripts/smoke_mcp.py`).
- Never commit `.env`, `.venv`, screenshots, traces, IPC data, personal backups,
  logs or local paths. `excp/scripts/check_forbidden_paths.py` enforces this.

## Syncing upstream

1. `git fetch https://github.com/google/artemis.git main`
2. Fast-forward `upstream/main` to the fetched commit and push it. This is a
   fast-forward, never a force push.
3. Create `excp/sync-<short-sha>` from `main` and `git merge upstream/main`.
   Merge, do not rebase, so that history is preserved.
4. Resolve conflicts in the patched files. For each EXCP patch, re-read its
   document and confirm the behaviour still holds. Also re-check the dormant path
   noted in EXCP-0003 (`artemis/config/core/engine.py`): if anything imports it
   now, extend EXCP-0003.
5. Run every gate in `excp/README.md`, on Python 3.12 and 3.13 where available.
6. Update `excp/release.json` (`upstream.base_commit`, `uv_lock_sha256`, tests)
   and `excp/CHANGELOG.md`.
7. Open a pull request into `main`. The Reviewer Team approves it.

If upstream adopts an EXCP patch, delete that patch's code in the sync merge.
Mark its document "Superseded by upstream <sha>" and keep the document.

## Cutting a release

1. Make sure all gates passed on the commit that will be released, and record the
   results in `excp/release.json` → `tests`.
2. Merge the release pull request into `main`.
3. Tag the merge commit: `git tag -a excp-X.Y.Z <sha> -m "<summary>"` and
   `git push origin excp-X.Y.Z`. Tags are never moved or deleted. A bad release is
   superseded by a new version.
4. Compute `uv.lock` SHA-256 at the tag and confirm it matches `release.json`.
5. Update the `artemis-setup` plugin pin (`artemis-release.json`): tag, **commit
   SHA**, `uv_lock_sha256`. Then release the plugin. The plugin verifies that the
   cloned tag resolves to exactly that SHA and refuses anything else.

## Versioning

`excp-MAJOR.MINOR.PATCH`:

- **MAJOR** changes when an MCP tool name, registration or behaviour changes
  incompatibly;
- **MINOR** changes on an upstream sync or a new company patch;
- **PATCH** changes for fixes.
