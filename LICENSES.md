# Licenses in this repository

This repository combines an open-source component by Google LLC with plugins and tooling by
Mohamed A. Elkhateeb. There is no single license for every file; each path is covered as follows.

| Path | License | Copyright | Files |
|---|---|---|---|
| `components/artemis/` (original ARTEMIS code) | Apache License 2.0 | Google LLC | `components/artemis/LICENSE` (unchanged from upstream) |
| Changes to upstream files inside `components/artemis/` | Apache License 2.0 | Mohamed A. Elkhateeb (the changes); Google LLC (the original file) | `components/artemis/NOTICE-CUSTOM.md`; each changed file carries a "Modified by Mohamed A. Elkhateeb" notice under its Google header |
| New custom files inside `components/artemis/` (`artemis_custom/`, `tests/unit/custom/`, `tests/unit/mcp/test_adb_server_device_selection.py`, `NOTICE-CUSTOM.md`) | Apache License 2.0 | Mohamed A. Elkhateeb (`Copyright (c) Mohamed A. Elkhateeb` header) | `components/artemis/NOTICE-CUSTOM.md` |
| `components/artemis/third_party/mobile_use/` | Apache License 2.0 | Minitap | `components/artemis/third_party/mobile_use/LICENSE` and `NOTICE` (unchanged) |
| `plugins/artemis-setup/` | MIT License | Mohamed A. Elkhateeb | `plugins/artemis-setup/LICENSE` |
| `plugins/artemis-flutter-qa/` | MIT License | Mohamed A. Elkhateeb | `plugins/artemis-flutter-qa/LICENSE` |
| Everything else (root files, `docs/`, `tools/`, `.claude-plugin/`) | MIT License | Mohamed A. Elkhateeb | `LICENSE` at the repository root |

## Scope of the root `LICENSE`

The root [`LICENSE`](LICENSE) is the standard MIT License text. It covers everything in this
repository **except** the directory `components/artemis/`, which is ARTEMIS by Google LLC with custom
modifications and is licensed under the Apache License, Version 2.0 (see
[`components/artemis/LICENSE`](components/artemis/LICENSE) and
[`components/artemis/NOTICE-CUSTOM.md`](components/artemis/NOTICE-CUSTOM.md)), including its third-party
code under `components/artemis/third_party/` (see the `LICENSE` and `NOTICE` files there). Each plugin
under `plugins/` also carries its own copy of the MIT License.

Notes:

- The custom changes inside `components/artemis/` stay under the Apache License 2.0 so that the
  ARTEMIS component keeps one license. The Apache License 2.0, like MIT, allows use, copying,
  modification and redistribution, including commercial use.
- The MIT License of the plugins does not apply to ARTEMIS. `artemis-setup` downloads a pinned
  ARTEMIS release from this repository; that release keeps its own Apache License 2.0 and notices.
- Python dependencies installed from PyPI keep their own licenses (see `components/artemis/uv.lock`).
- The Google and Minitap license and notice files must never be edited or removed;
  `tools/check_monorepo.py` and `components/artemis/artemis_custom/scripts/check_forbidden_paths.py`
  fail if they change.
