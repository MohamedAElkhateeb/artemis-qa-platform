> **Superseded (2026-12-13):** this document comes from the former standalone `artemis-flutter-qa`
> repository, which was merged into artemis-platform and deleted. Release the plugin with
> `docs/MAINTAINING.md` at the repository root ("Releasing a plugin" and "artemis-flutter-qa
> specifics"): work on a branch and open a PR (never push to `main`), there is no root
> `MANIFEST.sha256` any more, and the marketplace is `artemis-platform` (installed copies are under
> `~/.claude/plugins/cache/artemis-platform/artemis-flutter-qa/<version>/`). Kept for history; the
> original text follows unchanged.

# Maintaining ARTEMIS Flutter QA

For **the plugin maintainer**: how to change the plugin and release a new version. Users only need
`INSTALL.md`.

## What users actually install

| Path | Installed? | Change needs a version bump? |
|---|---|---|
| `plugins/artemis-flutter-qa/` (skill, references, scripts, schemas, templates, tests, plugin README) | **yes** — copied to `~/.claude/plugins/cache/artemis-flutter-qa/artemis-flutter-qa/<version>/` | **yes, always** |
| `.claude-plugin/marketplace.json` | read when the marketplace is added or updated | only if the plugin entry changes meaning |
| root docs (`README.md`, `INSTALL.md`, `COLLEAGUE-*.md`, `MAINTAINING.md`, `CHANGELOG.md`, `docs/`) | no | no — note it in `CHANGELOG.md` as documentation only |

The installed copy is keyed by the `version` in `plugins/artemis-flutter-qa/.claude-plugin/plugin.json`
(the cache folder is named after it). If you change anything under `plugins/artemis-flutter-qa/` and
keep the same version, users keep their old copy. Set the version **only** in `plugin.json`, never
also in `marketplace.json`.

## Choosing the new version

| Change | Version |
|---|---|
| a fix that changes no rule, schema key or output format | patch: `1.0.0` → `1.0.1` |
| a new capability that existing profiles, catalogs and runs still work with | minor: `1.0.x` → `1.1.0` |
| a change that existing profiles, catalogs, approvals or results must be migrated for (a required profile key, a schema change, a status value) | major: `1.x` → `2.0.0` |

Separate from the plugin version, every file in `references/` carries `rules-version` and a changelog
table whose rows are marked `semantic` or `editorial`. A rule change is semantic: bump that file's
`rules-version` and add a row (`references/statuses.md` must change together with the report
validator). A wording-only change is an editorial row with the same `rules-version`. Projects notice
both: `changes.py` requests a full re-analysis when a `rules-version` or any template file changes.

## Release cycle

Work from a clean, up-to-date clone of `main`:

```
git clone https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa
cd artemis-flutter-qa
```

1. **Make the change** under `plugins/artemis-flutter-qa/`. Add or update tests in `tests/` for any
   behaviour change. Never add project data: no real profile, catalog, approval, host, account, run,
   evidence, token or personal path. The only sample project is the synthetic fixture
   `tests/fixtures/app_b/` (example domains).
2. **Bump the version** in `plugins/artemis-flutter-qa/.claude-plugin/plugin.json`.
3. **Update `CHANGELOG.md`**: a new section `## <version> — <date>` with what changed, what users must
   do (for example a one-time full re-analysis), and what was validated and what was not run.
   Update `README.md`, `INSTALL.md` and `COLLEAGUE-*.md` where a version number, a test count, a
   command or an output they quote changed.
4. **Run the self-test** (no device, no network) from the repository root:

   ```
   python -I -B -X utf8 -W error::ResourceWarning -m unittest discover -s plugins/artemis-flutter-qa/tests
   ```

   It must end `OK`. A failure of `test_no_project_specific_terms` means a distinctive project value
   reached the plugin — remove it; never weaken the guard to pass.
5. **Validate the manifests:**

   ```
   claude plugin validate . --strict
   claude plugin validate plugins/artemis-flutter-qa --strict
   ```

   Both must print `Validation passed`.
6. **Scan for leaks.** The guard test only knows the profiles inside this repository, so also search
   for your own project's names and hosts, and for secrets and personal paths, for example:

   ```
   git grep -n -i -E "<your app or company names>|<your hosts>|Bearer [A-Za-z0-9]{12,}|BEGIN [A-Z ]*PRIVATE KEY|C:/Users/|/home/"
   ```

   Expected hits are the fake fixtures in `tests/` only (for example `Bearer abcdefghijklmnop`).
   Never commit `.env`, `*.secrets.json`, MCP configuration, run folders or evidence.
7. **Line endings.** `.gitattributes` keeps every text file LF. Check after staging:

   ```
   git add -A
   git ls-files --eol | grep "i/crlf" || echo "no CRLF in the index"
   ```
8. **Regenerate and verify `MANIFEST.sha256`** (every tracked file except the manifest itself):

   ```
   git ls-files | grep -v '^MANIFEST.sha256$' | LC_ALL=C sort | xargs -d '\n' sha256sum > MANIFEST.sha256
   sha256sum -c MANIFEST.sha256 | grep -v ': OK$' || echo "manifest OK"
   ```

   (Git Bash on Windows, or any Linux / macOS shell with GNU coreutils.)
9. **Review the diff** (`git diff --cached --stat`, then the full diff): only the files you meant to
   change, and for a documentation-only release nothing under `plugins/`.
10. **Commit and push** — never force-push; `main` is what users install:

    ```
    git commit -m "Release ARTEMIS Flutter QA <version>"
    git push origin main
    git ls-remote origin main
    ```

    If the team works with pull requests, push a branch and merge it into `main` instead.
11. **Test the published version from Azure** in an isolated Claude Code configuration, so your own
    installation is not touched. Use a short folder (deep paths hit the Windows path-length limit):

    ```
    export CLAUDE_CONFIG_DIR=<short empty folder>
    claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa
    claude plugin install artemis-flutter-qa@artemis-flutter-qa
    claude plugin list --json
    python -I -B -X utf8 -m unittest discover -s "<installPath>/tests"
    ```

    `list` must show the new version, and the self-test must end `OK`. Then remove that folder.
12. **Tell the team** to update and restart Claude Code:

    ```
    claude plugin marketplace update artemis-flutter-qa
    claude plugin update artemis-flutter-qa@artemis-flutter-qa
    ```

## Documentation-only changes

Steps 3, 6, 7, 8, 9 and 10 only: no version bump, `CHANGELOG.md` gets a "Documentation" section, and
`git diff --stat` shows nothing under `plugins/`. Users need no update.

## Never

- Force-push, rewrite `main`, or reuse a released version number for different content.
- Put a token, password or user name in a URL, a command, a file or a commit.
- Add real project data, evidence or reports to this repository.
- Change behaviour without a test, or weaken a guard or validator to make a test pass.
