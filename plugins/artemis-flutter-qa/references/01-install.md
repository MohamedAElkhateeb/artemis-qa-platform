# Install, prerequisites, dependencies, cleanup (stages 1, 22)

rules-version: 1

Everything machine-specific stays outside the repository: the ARTEMIS install, the MCP registration
and credential environment variables. The plugin (Core) and the project package (`.qa/`) contain no
personal path, host credential or key.

**The Core is a Claude Code plugin.** It is installed from the team marketplace
(`claude plugin install artemis-flutter-qa@artemis-platform`) into the plugin cache;
`${CLAUDE_PLUGIN_ROOT}` is that installed folder. Installing it does **not** install or configure
ARTEMIS, register its MCP servers or connect a device: section 2 does that, once per machine.

## 1. Dependencies

| Dependency | Version | Used for | Check |
|---|---|---|---|
| Python | ≥ 3.11 (standard library only; `tomllib`) | every script | `python --version` |
| git | any recent | run-folder ignore check, D14 safety | `git --version` |
| Android platform-tools (`adb`) | any recent | read-only device listing, logcat capture, `dumpsys package` | `adb version` |
| Claude Code | with plugin support (`claude plugin`) | runs the skill | `claude --version`; `claude plugin list` shows `artemis-flutter-qa` |
| ARTEMIS | the team's build with `artemis-adb` (`list_devices`, `select_device` for device-gate method (a)) | device observation and actions | `mobile_diagnose` |
| An Android device or emulator | authorized, state `device` | execution | `adb devices -l` |

No pip package, no Node and no Flutter SDK are needed by the scripts. Flutter or Node is only needed if the
project's `build.instructions` say the tester builds the app. A React Native app's debug build must
include `react-native/artemisHttpLogger.js` (see `react-native/README.md`).

## 2. ARTEMIS and MCP (machine configuration)

1. **Install and register ARTEMIS with the `artemis-setup` plugin** (same marketplace:
   `claude plugin install artemis-setup@artemis-platform`). Run `/artemis-setup:check`, then
   `/artemis-setup:setup`, restart Claude Code, then `/artemis-setup:verify`. It installs the pinned
   custom ARTEMIS release and registers both servers at user scope under exactly the names this
   skill uses (`artemis`, `artemis-adb`), with no LLM key. If `artemis` and `artemis-adb` are already
   registered, do not register them again: run `/artemis-setup:verify` instead. Never edit those
   registrations by hand.
2. **Fallback only** — when `artemis-setup` cannot be used on this machine and the user asks for a
   manual install: install ARTEMIS in a folder of their choice (`<ARTEMIS_DIR>`) with its own virtual
   environment, and register both servers at user scope (never in the repository):
   ```
   claude mcp add artemis -s user -e PYTHONUNBUFFERED=1 -e PYTHONPATH=<ARTEMIS_DIR> -- <PYTHON> -m mcp_server
   claude mcp add artemis-adb -s user -e PYTHONPATH=<ARTEMIS_DIR> -- <PYTHON> -m artemis.mcp.adb_server
   ```
   `<PYTHON>` is `<ARTEMIS_DIR>\.venv\Scripts\python.exe` on Windows, `<ARTEMIS_DIR>/.venv/bin/python`
   on macOS / Linux. `templates/mcp.json` shows the same as a configuration block.
3. Restart Claude Code (or `/mcp` → Reconnect) and check: `claude mcp list` shows both connected;
   `mobile_diagnose` verdict `ready` or `degraded`. Ignore LLM-credential findings: this skill never
   uses `mobile_run_task` and needs no LLM key. Never ask for or paste a key.
4. **ARTEMIS `.env` and configuration are read when a server starts.** After a change, reconnect.
   A device pin there (`ARTEMIS_DEVICE_ID`, `ANDROID_SERIAL`, `ADB_DEVICE_SERIAL`) can force one
   device; the device gate (`02-artemis-tools.md`) is still the only proof of the target device.
   `discover_project.py` lists such keys by name for the project's own `.env` files (P4).

## 3. Project setup (once per project)

1. Onboarding: `03-onboarding.md` → `.qa/project.toml` (or `.qa/<app>/project.toml`), checked with
   `qa_profile.py check`.
2. **Run folder must be git-ignored (D14).** `runs.dir` (for example `qa/`) needs an ignore rule in
   the project's `.gitignore`, committed so every clone has it. Until it exists, `init_run.py`
   refuses to create a run and `cleanup_run.py` reports `GIT SAFETY`. Adding or committing the rule
   is the project owner's decision; never edit `.gitignore` without approval.
3. Credentials: only the names of environment variables are recorded (`credentials.env_vars`). The
   tester sets them in their own shell; they are never typed into the chat.

## 4. Self-test of the plugin

From the project root (`<skill>` = the installed plugin folder: `${CLAUDE_PLUGIN_ROOT}` inside a
session, or `installPath` from `claude plugin list --json` in a terminal):

```
python -I -B -X utf8 -W error::ResourceWarning -m unittest discover -s <skill>/tests
```

All tests use synthetic data (Fixture B, `tests/fixtures/app_b`) and temporary folders; none needs a
device, the network or a project's real data. A test that cannot run (for example no git) is
reported as skipped, never as passed.

## 5. Cleanup and final validation (stage 22)

```
cleanup_run.py [--app <app>]            # dry run: lists what would be removed + git safety
cleanup_run.py [--app <app>] --apply    # removes exactly that list
```

It only removes temporary items (`<runs.dir>/_staging/` leftovers, `.results-*.tmp`, `__pycache__`
in the plugin folder). It never touches a run's `evidence/`, `results.json`, `run_env.json`, `scope.md`,
`report/`, `perf/`, `Postman/` or the project package. Show the dry run to the user before `--apply`.

## Changelog

| Date | Version | Change |
|---|---|---|
| 2026-12-10 | 1 | First version (M15). |
| 2026-12-13 | 1 | Editorial (plugin packaging): the Core is installed as a Claude Code plugin; self-test path from the installed plugin. No rule changed. |
| 2026-12-13 | 1 | Editorial (plugin 1.0.1): install id `artemis-flutter-qa@artemis-platform`; section 2 installs ARTEMIS with the `artemis-setup` plugin, the manual registration is a fallback. No testing rule, status, schema or output changed. |
| 2026-12-15 | 1 | Editorial (plugin 1.0.2): "company ARTEMIS release" reads "custom ARTEMIS release". No testing rule, status, schema or output changed. |
