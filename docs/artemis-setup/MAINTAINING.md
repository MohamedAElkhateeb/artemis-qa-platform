> **Superseded (2026-12-13):** this document comes from the former standalone `artemis-setup` repository,
> which was merged into artemis-platform and deleted. Its release steps (tag `excp-X.Y.Z` in the
> `artemis` repository, `MANIFEST.sha256`, tag `vX.Y.Z`) no longer apply: follow `docs/MAINTAINING.md`
> at the repository root. The "Rules" and "Test hooks" sections are still accurate. The original text
> follows unchanged.

# Maintaining artemis-setup

## Releasing a new ARTEMIS version through the plugin

1. Publish the ARTEMIS release first (see `excp/MAINTAINING.md` in the `artemis`
   repository): merge the release PR, create the annotated tag `excp-X.Y.Z`, and
   push the tag.
2. In `plugins/artemis-setup/artemis-release.json`, set `version`, `tag`, the
   **full 40-character commit SHA** the tag points to, and `uv_lock_sha256`
   (`Get-FileHash uv.lock -Algorithm SHA256` at that tag). Update `patches`,
   `upstream.base_commit` and `servers.*.required_tools` if they changed.
3. Bump `plugins/artemis-setup/.claude-plugin/plugin.json` `version`. Claude Code
   only offers an update when this changes.
4. Run the tests:

   ```
   cd plugins/artemis-setup
   python -m unittest discover -s tests -v
   claude plugin validate . --strict
   ```

5. Run an isolated end-to-end install (temporary `ARTEMIS_SETUP_HOME`
   and `CLAUDE_CONFIG_DIR`, with `ARTEMIS_SETUP_ALLOW_TEMP=1`). See
   `docs/E2E-TEST.md`.
6. Regenerate `MANIFEST.sha256`, update `CHANGELOG.md`, and open a PR. After the
   merge, tag the plugin repository `vX.Y.Z`.

## Rules

- `artemis-release.json` `commit` must be a full SHA. The script refuses to
  install `PENDING-PUBLICATION` or anything that does not match.
- Never point the pin at a branch.
- The script stays standard-library only (Python ≥ 3.9).
- The plugin must not declare MCP servers (`.mcp.json`). Registrations are
  user-scope entries named exactly `artemis` and `artemis-adb`, because the
  `artemis-flutter-qa` plugin and the user rules call those names.
- Never add device actions to setup or verify.

## Test hooks (not for colleagues)

| Variable | Effect |
|---|---|
| `ARTEMIS_SETUP_HOME` | install root instead of `%LOCALAPPDATA%\artemis-setup` |
| `ARTEMIS_SETUP_ALLOW_TEMP=1` | allow an install root inside the temp directory |
| `ARTEMIS_SETUP_PIN_FILE` | use another pin file |
| `ARTEMIS_SETUP_CLAUDE` / `_UV` / `_GIT` / `_ADB` | tool overrides (a `.py` path runs with the current Python) |
| `ARTEMIS_SETUP_PYTHON` | interpreter for the release venv |
| `CLAUDE_CONFIG_DIR` | Claude Code reads/writes `<dir>/.claude.json` (verified 2026-12-13) |
| `install --source <path or URL>` | clone from another git source (the tag and SHA checks still apply) |
