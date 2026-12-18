# Changelog — artemis-qa-platform (repository level)

Component changelogs: ARTEMIS `components/artemis/artemis_custom/CHANGELOG.md`,
artemis-setup `docs/artemis-setup/CHANGELOG.md`, artemis-qa
`docs/artemis-qa/CHANGELOG.md`.

## 2026-12-18 — artemis-setup 1.0.5

- First setup is simpler: setup offers to install missing Python, uv, Git and platform-tools with
  winget and to put `adb` on PATH (one yes), needs no restart before installing, and shows its
  progress with the download size. The installed ARTEMIS release is unchanged.

## 2026-12-18 — artemis-setup 1.0.4

- Installs ARTEMIS custom-1.1.0 (tag `artemis-custom-1.1.0`), so artemis-qa 1.2.0 gets the compact
  hierarchy. `/artemis-setup:update` moves an existing install; `/artemis-setup:rollback` goes back.

## 2026-12-18 — artemis-qa 1.2.0, ARTEMIS custom-1.1.0 (prepared)

- ARTEMIS: `get_ui_hierarchy` takes an optional `compact` flag (ARTEMIS-CUSTOM-0004); without it the
  output is unchanged. The release tag `artemis-custom-1.1.0` and the artemis-setup pin follow.
- artemis-qa: each test step reads the compact hierarchy, and loading re-checks skip the screenshot.

## 2026-12-18 — artemis-qa 1.1.1

- React Native logger: Expo SDK 56+ `fetch()` calls are now recorded, and the logger no longer changes how
  the app's requests are delivered. Copy the new `artemisHttpLogger.js` into apps that use 1.1.0.

## 2026-12-18 — artemis-qa 1.1.0

- The QA plugin is renamed `artemis-qa` (formerly `artemis-flutter-qa`); its skill is `mobile-qa`
  (formerly `flutter-qa`): install with `claude plugin install artemis-qa@artemis-platform`, run
  `/artemis-qa:mobile-qa`. Older entries keep the old names.
- React Native support: an HTTP logger for the app's debug build, a capture adapter, discovery of React
  Native projects, and `React Native` as a defect owner. Flutter projects need no change.

## 2026-12-17 — ARTEMIS custom-1.0.1, artemis-setup 1.0.3, artemis-flutter-qa 1.0.3

- artemis-flutter-qa 1.0.3 fixes secrets that stayed in captured API evidence. See its changelog for the
  check to run on older run folders.
- The setup plugin now installs ARTEMIS `custom-1.0.1`, whose notices match this repository
  (`NOTICE-CUSTOM.md`). The code is the same as `excp-1.0.0`.
- Earlier tags and commits are unchanged and keep the notices they were released with.

## 2026-12-15 — public release on GitHub

- Published as a public repository: <https://github.com/MohamedAElkhateeb/artemis-qa-platform>. Installation needs no account or sign-in.
- Licensing: the plugins, tooling and documentation are MIT, Copyright (c) Mohamed A. Elkhateeb
  (`LICENSE`, plus a copy in each plugin). ARTEMIS stays Apache-2.0 (Google LLC); the custom
  ARTEMIS changes are Copyright (c) Mohamed A. Elkhateeb under the same Apache-2.0 license.
  The former proprietary, internal-use notices and the pending legal-confirmation notes are removed.
  See `LICENSES.md`.
- ARTEMIS: custom patches renamed `ARTEMIS-CUSTOM-0001..0003` (formerly `EXCP-0001..0003`); the
  distribution folder `components/artemis/excp/` is now `components/artemis/artemis_custom/`; changed
  upstream files carry "Modified by Mohamed A. Elkhateeb". The installed release (`excp-1.0.0`) is
  unchanged.
- Plugins 1.0.2 (`artemis-setup`, `artemis-flutter-qa`): GitHub URLs, author and MIT license; the
  setup pin installs ARTEMIS from the public repository. See the plugin changelogs.
- Documentation rewritten for public use: `README.md`, `docs/INSTALL.md`, `docs/INSTALL.ar.md`,
  `docs/ONBOARDING.md`, `docs/ARCHITECTURE.md`, `docs/MAINTAINING.md`, the acceptance checklist and
  the Flutter QA usage guide now use the GitHub repository and need no sign-in.
- Removed from the current tree (still in the Git history): `docs/MIGRATION.md`,
  `docs/VALIDATION-REPORT.md`, the superseded documents of the former standalone plugin
  repositories under `docs/artemis-setup/` and `docs/artemis-flutter-qa/` (install guides, READMEs,
  maintenance notes, trial checklist, legacy marketplace and manifest files) and the Arabic PDF
  guide, which described the former private repositories and install steps.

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
