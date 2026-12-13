# Changelog

## Documentation — 2026-12-13 (plugin unchanged, still 1.0.0)

Repository documentation only; nothing under `plugins/artemis-flutter-qa/` changed, so installed copies
are identical and no update is needed.
- `README.md`: "What you need" and "What you get" sections; new files listed.
- `COLLEAGUE-QUICKSTART.md`: existing-catalog vs generated-catalog test-case IDs, with actual output
  from the fixture (C.5); exit-code table (F).
- New `MAINTAINING.md`: release cycle for a new plugin version.
- New `docs/ARTEMIS-Flutter-QA-Colleague-Guide-AR.pdf`: Arabic guide for the team.
- `.gitattributes`: PDF files are binary (no line-ending conversion).

## 1.0.0 — 2026-12-13

First release as a Claude Code plugin marketplace. The skill's behaviour (Core rules version 1) is
unchanged from the colleague handover package of 2026-12-13; the report scripts produce
byte-identical output to the reference runs.

Packaging
- Marketplace `artemis-flutter-qa` with the plugin `artemis-flutter-qa` (display name "ARTEMIS
  Flutter QA"). Skill moved to `skills/flutter-qa/SKILL.md`; invoked as
  `/artemis-flutter-qa:flutter-qa`; `disable-model-invocation: true` kept.
- `SKILL.md` resolves the Core as `${CLAUDE_PLUGIN_ROOT}` and runs scripts from the project root; the
  plugin folder is read-only — all QA data stays in the project.
- `references/01-install.md`: plugin install and self-test (editorial; rules version stays 1).
- New repository docs: `README.md`, `INSTALL.md`, `COLLEAGUE-QUICKSTART.md`, `COLLEAGUE-TRIAL.md`
  (adapted from the handover package), `LICENSE`, `MANIFEST.sha256`.

Fixes
- Guard test `test_no_project_specific_terms`: generic environment / infrastructure labels built only
  from generic parts (for example `uat-api`, `qa-api-v2`, `cms`) are no longer treated as project
  terms. Distinctive values (app id parts, display name, company domains, tenant header) are still
  detected. Regression tests: `tests/test_guard_terms.py`.
- Test-case ID format: `templates/project.toml` and `schemas/project.schema.json` now describe the
  format `catalog_lint.py` enforces, `<id_prefix>-TC-NNN` (e.g. `EX-TC-001`); the template's example
  prefix is `EX`. Regression tests: `tests/test_id_format.py`.

Upgrade note for projects that used the handover copy under `.claude/skills/flutter-qa/`: remove that
copy after installing the plugin. Because the profile template changed, the first `changes.py` run after the
switch reports a changed template (`project.toml`) and asks for one full re-analysis; that is expected.

Validated: Windows 11, Python 3.13, git 2.56, Claude Code 2.1.346 — 193 unit tests, golden diff,
isolated install. Not run: device end-to-end from the installed plugin, a colleague's machine,
macOS / Linux, Python 3.11 / 3.12.
