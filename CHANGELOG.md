# Changelog — artemis-platform (repository level)

Component changelogs: ARTEMIS `components/artemis/excp/CHANGELOG.md`,
artemis-setup `docs/artemis-setup/CHANGELOG.md`, artemis-flutter-qa
`docs/artemis-flutter-qa/CHANGELOG.md`.

## Documentation — 2026-12-13: post-migration audit (no component changed)

- `docs/INSTALL.md`: Python check `python --version` (the Store Python has no `py` launcher);
  Azure sign-in check; removal of both old marketplaces; `claude mcp list` check of both servers;
  first QA run; full uninstall; troubleshooting for marketplace and plugin installs.
- `docs/MIGRATION.md`, `docs/MAINTAINING.md`: the former repositories were deleted; published-version
  test and artemis-flutter-qa release rules added to the maintenance guide.
- `docs/VALIDATION-REPORT.md`: post-merge validation from Azure.
- `docs/COLLEAGUE-ACCEPTANCE-CHECKLIST.md`: item 11 describes what the `env-isolation` check tests.
- `README.md`: component versions are read from each `plugin.json`; usage guide link.
- Imported documents: notes on the parts that still describe the former repositories
  (`docs/artemis-setup/MAINTAINING.md`, `docs/artemis-setup/docs/QA-PLUGIN-INTEGRATION.md`,
  `docs/artemis-flutter-qa/MAINTAINING.md`, the QA quickstart, the Arabic PDF guide).

## 2026-12-13 — repository published; former repositories deleted

- PR 2395 (Reviewer Team approved) merged the monorepo into `main` as `dddb863` (merge commit, no
  squash). Annotated tags: `artemis-excp-1.0.0` → `7114736`, `artemis-setup-1.0.0` → `d7ca15d`,
  `artemis-flutter-qa-1.0.0` → `d7ca15d`.
- Re-validated from a fresh Azure clone (see `docs/VALIDATION-REPORT.md`), then the former
  repositories `artemis`, `artemis-setup` and `artemis-flutter-qa` were deleted from Azure DevOps.

## 2026-12-13: monorepo created

- Imported, with full history and original SHAs (see `docs/MIGRATION.md`):
  - ARTEMIS `excp-1.0.0` (artemis PR 2391 merge `d890187a`) → `components/artemis/`,
    tagged `artemis-excp-1.0.0` (`7114736`);
  - artemis-setup `fd81898` → `plugins/artemis-setup/`;
  - artemis-flutter-qa 1.0.0 `9e42ea3` → `plugins/artemis-flutter-qa/`, plus its seven staged,
    previously uncommitted documentation changes.
- One marketplace `artemis-platform` with `artemis-setup` and `artemis-flutter-qa`.
- artemis-setup installs ARTEMIS from `components/artemis` of this repository (pin schema 2).
- Root documentation: `README.md`, `LICENSES.md`, `docs/INSTALL.md`,
  `docs/COLLEAGUE-ACCEPTANCE-CHECKLIST.md`, `docs/ARCHITECTURE.md`, `docs/MAINTAINING.md`,
  `docs/MIGRATION.md`; repository gate `tools/check_monorepo.py`.
- Component versions unchanged: ARTEMIS `excp-1.0.0`, artemis-setup `1.0.0`,
  artemis-flutter-qa `1.0.0`.
