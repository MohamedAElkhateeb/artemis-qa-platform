# Changelog — artemis-platform (repository level)

Component changelogs: ARTEMIS `components/artemis/excp/CHANGELOG.md`,
artemis-setup `docs/artemis-setup/CHANGELOG.md`, artemis-flutter-qa
`docs/artemis-flutter-qa/CHANGELOG.md`.

## Unreleased — 2026-12-13: monorepo created (local, not yet published)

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
