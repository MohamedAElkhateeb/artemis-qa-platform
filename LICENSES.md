# Licenses in this repository

This repository mixes an open-source component and internal company plugins. There is no single
repository-wide license; each path is covered as follows.

| Path | License | Files |
|---|---|---|
| `components/artemis/` | Apache License 2.0, Copyright Google LLC; modified by EXCP | `components/artemis/LICENSE` (unchanged from upstream), `components/artemis/NOTICE-EXCP.md` (company modifications), per-file "Modified by EXCP" notices |
| `components/artemis/third_party/mobile_use/` | Apache License 2.0 (Minitap) | `components/artemis/third_party/mobile_use/LICENSE` and `NOTICE` (unchanged) |
| new EXCP files inside `components/artemis/` | Apache License 2.0, "Copyright 2026 ExProtectionProduects (EXCP)" header | see `NOTICE-EXCP.md` |
| `plugins/artemis-setup/` | Proprietary, internal use only | `docs/artemis-setup/LICENSE` |
| `plugins/artemis-flutter-qa/` | Proprietary, internal use only | `docs/artemis-flutter-qa/LICENSE` |
| everything else (root files, `docs/`, `tools/`) | Proprietary, internal use only | same terms as the plugins |

The Google and Minitap license and notice files must never be edited or removed;
`tools/check_monorepo.py` and `components/artemis/excp/scripts/check_forbidden_paths.py` fail if
they change.

Pending: Legal confirmation of the copyright holder name "ExProtectionProduects (EXCP)" used in the
EXCP headers and `NOTICE-EXCP.md`.
