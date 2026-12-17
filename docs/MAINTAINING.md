# Maintaining artemis-platform

Rules for every change:

- One change touches one component where possible. `python tools/check_monorepo.py` lists the
  components a branch changes compared with `main`.
- Work on a branch and open a pull request into `main`; never force-push `main`.
- Never commit `.env`, `.venv`, keys, tokens, screenshots, traces, IPC data, run folders, caches,
  personal backups or personal paths. `tools/check_monorepo.py` must print `RESULT: PASS`.
- Keep this clone byte-exact: `git config core.autocrlf false` (the `uv.lock` pin is a hash of the
  LF blob).
- Mark anything not tested as `NOT RUN`; never claim acceptance that did not happen.

## Tests per component

Run from the repository root (Windows, no device, no network unless stated).

| Component | Command | Notes |
|---|---|---|
| ARTEMIS | `cd components/artemis` then `uv sync --locked` (system Python 3.13, `UV_PYTHON_PREFERENCE=only-system`) and `.venv\Scripts\python -m pytest tests/unit tests/tools packages/artemis-client/tests -q` | needs a dummy `GEMINI_API_KEY` value as upstream does (no network); do not set `ARTEMIS_KEEP_DEVICE_AWAKE` for the unit suite |
| ARTEMIS smoke | `.venv\Scripts\python artemis_custom/scripts/smoke_mcp.py --python .venv\Scripts\python.exe --root .` | both MCP servers, no LLM key, no device |
| ARTEMIS gate | see "ARTEMIS release gate" below | |
| artemis-setup | `python -I -B -X utf8 -m unittest discover -s plugins/artemis-setup/tests` | includes a check that the pin matches this repository |
| artemis-setup E2E | `python plugins/artemis-setup/tests/e2e_isolated.py --artemis-repo <scratch clone> --commit-a <pinned commit> --work <dir outside temp>` | real claude/git/uv in a temporary config; see `plugins/artemis-setup/docs/E2E-TEST.md` |
| artemis-flutter-qa | `python -I -B -X utf8 -W error::ResourceWarning -m unittest discover -s plugins/artemis-flutter-qa/tests` | must end `OK` |
| Manifests | `claude plugin validate . --strict`, and the same for each `plugins/<name>` | |
| Repository gate | `python tools/check_monorepo.py` | |

## Releasing a plugin

1. Change files under `plugins/<name>/` only, with tests.
2. Bump `version` in `plugins/<name>/.claude-plugin/plugin.json` (otherwise users do not get the
   update) and add a section to `docs/<name>/CHANGELOG.md` (what changed, what was validated,
   what was not run).
3. Run that plugin's tests, the strict validations and the repository gate.
4. PR to `main`; after the merge, tag the merge commit `<name>-<version>` (annotated) and push the
   tag.
5. Test the published version from GitHub in an isolated Claude Code configuration, so your own
   installation is not touched (use a short, empty folder; deep paths hit the Windows path-length
   limit):

   ```
   $env:CLAUDE_CONFIG_DIR = "<short empty folder>"   # PowerShell
   claude plugin marketplace add https://github.com/MohamedAElkhateeb/artemis-qa-platform
   claude plugin install <name>@artemis-platform
   claude plugin list --json
   ```

   `list` must show the new version. Then delete that folder.
6. Users update with `claude plugin marketplace update artemis-platform`,
   `claude plugin update <name>@artemis-platform`, restart Claude Code.

A change outside `plugins/` (root documents, `docs/`, `tools/`) needs no version bump: users do not
install those files. Record it in the root `CHANGELOG.md`.

### artemis-flutter-qa specifics

| Change | Version |
|---|---|
| a fix that changes no rule, schema key or output format | patch (`1.0.0` → `1.0.1`) |
| a new capability that existing profiles, catalogs and runs still work with | minor (`1.0.x` → `1.1.0`) |
| a change that existing profiles, catalogs, approvals or results must be migrated for (a required profile key, a schema change, a status value) | major (`1.x` → `2.0.0`) |

- Every file in `plugins/artemis-flutter-qa/references/` carries `rules-version` and a changelog
  table whose rows are `semantic` or `editorial`. A rule change is semantic: bump that file's
  `rules-version` and add a row (`references/statuses.md` changes together with the report
  validator). A wording-only change is an editorial row with the same `rules-version`. Projects
  notice both: `changes.py` requests a full re-analysis when a `rules-version` or a template changes.
- Never add project data to the plugin: no real profile, catalog, approval, host, account, run,
  evidence, token or personal path. The only sample project is the synthetic fixture
  `tests/fixtures/app_b/`. A failure of `test_no_project_specific_terms` means a project value
  reached the plugin — remove it; never weaken the guard. The guard only knows the profiles it can
  find, so also search for your own project's names and hosts before a release, for example
  `git grep -n -i -E "<your app or company names>|<your hosts>" -- plugins/artemis-flutter-qa`.

## Releasing ARTEMIS (`artemis-custom-x.y.z`)

1. Change `components/artemis/` on a branch: patches follow
   `components/artemis/artemis_custom/MAINTAINING.md` (patch document, "Modified by Mohamed A. Elkhateeb" notice, tests).
   Update `components/artemis/artemis_custom/release.json` and `artemis_custom/CHANGELOG.md`.
2. Run the ARTEMIS full suite, smoke and gate. Pull request to `main`, reviewed.
3. Tag the merge commit `artemis-custom-x.y.z` and push the tag.
4. In a **second** PR, point setup at it: in `plugins/artemis-setup/artemis-release.json` set
   `version`, `tag`, `commit` (the tagged commit), `subdir_tree`
   (`git rev-parse <commit>:components/artemis`) and `uv_lock_sha256`
   (`git show <commit>:components/artemis/uv.lock | sha256sum`, upper case). Bump the setup
   plugin version. The setup unit test `PinMatchesMonorepo` fails if any of these is wrong. Run
   the E2E against the new tag.
5. Users: `claude plugin marketplace update artemis-platform`,
   `claude plugin update artemis-setup@artemis-platform`, then `/artemis-setup:update`.

## ARTEMIS release gate

`components/artemis/artemis_custom/scripts/check_forbidden_paths.py` compares the component with the
Google base. Inside the monorepo the paths of `git diff` are repository-relative, so run it on a
worktree of the component history, for example for the released `excp-1.0.0` (its gate lived under
`excp/` before the directory was renamed to `artemis_custom/`):

```
git worktree add ../artemis-gate 7549851b51073bb7662e5a0a86a8466cfb88fe69
cd ../artemis-gate && python excp/scripts/check_forbidden_paths.py --base 351ca8422f7b5b54e80a9c1ce03a222e02415b6b
```

`tools/check_monorepo.py` checks that `components/artemis` still equals the pinned release tree
and reports it when it does not (expected while a new ARTEMIS release is in progress).
Making the component gate monorepo-aware (`git diff --relative`) is a follow-up for the next
ARTEMIS release; it changes a file inside `components/artemis`.

## Syncing Google upstream

ARTEMIS was imported as a subtree merge, so the Google commits keep their SHAs and remain the
merge base. To take a newer upstream:

```
git fetch https://github.com/google/artemis.git main
git switch -c artemis/sync-<short-sha> main
git subtree merge --prefix=components/artemis FETCH_HEAD -m "ARTEMIS: sync upstream <short-sha>"
```

Then follow `components/artemis/artemis_custom/MAINTAINING.md` (re-check every custom ARTEMIS patch, update
`release.json`, full suite, gate), pull request, review, tag `artemis-custom-x.y.z`, and update the
setup pin as above.

This repository was assembled on 2026-12-13 from three earlier repositories (the ARTEMIS
distribution and the two plugins); their full history is preserved here, and all work happens here.
