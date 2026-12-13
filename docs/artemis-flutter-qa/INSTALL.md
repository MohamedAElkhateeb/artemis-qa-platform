> **Superseded (2026-12-13):** this document comes from the former standalone `artemis-flutter-qa` repository.
> Install from the single `artemis-platform` marketplace instead: see `docs/INSTALL.md` at the
> repository root. Kept for history; the original text follows unchanged.

# Installing ARTEMIS Flutter QA

| Item | Value |
|---|---|
| Marketplace name | `artemis-flutter-qa` |
| Plugin name | `artemis-flutter-qa` (display name "ARTEMIS Flutter QA") |
| Install id | `artemis-flutter-qa@artemis-flutter-qa` |
| Skill command | `/artemis-flutter-qa:flutter-qa` |
| Marketplace URL | `https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa` |

**What installing the plugin does — and does not do.** It copies the `flutter-qa` skill, its Python
scripts, schemas, templates, references and self-test into Claude Code's plugin cache. It does
**not** install ARTEMIS, register the ARTEMIS MCP servers, install Python, git or `adb`, connect a
device, or create anything in your project. Those steps are below (sections 6–8).

## 1. Requirements

- Claude Code with plugin marketplaces (`claude plugin --help` works; built and tested with 2.1.346).
- Read access to the Azure DevOps project **Common Project** in the `ExProtectionProduects`
  organization.
- Git with a credential helper that can sign in to Azure DevOps (Git Credential Manager is bundled
  with Git for Windows).
- For running QA (not for installing): Python 3.11+, `adb` on PATH, ARTEMIS, an Android device or
  emulator — see `COLLEAGUE-QUICKSTART.md` section A.

## 2. Access

Claude Code clones the marketplace with your existing git credentials; it has no field for a token.
Check that plain git can read the repository without asking for anything you cannot answer:

```
git ls-remote https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa
```

If a browser sign-in window opens, complete it once; Git Credential Manager remembers it. Never put a
personal access token or password in the URL, a command, a file or a chat.

## 3. Add the marketplace and install

Terminal:

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa
claude plugin install artemis-flutter-qa@artemis-flutter-qa
```

Inside Claude Code the same commands work with a leading slash:

```
/plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa
/plugin install artemis-flutter-qa@artemis-flutter-qa
```

Use the URL exactly as shown (no `.git` suffix, no user name or token in it). The default install
scope is `user` (all your projects). `-s project` records it in the project's
`.claude/settings.json` instead, for a team that wants it enabled per repository.

Restart Claude Code so a running session loads the plugin.

## 4. Verify

```
claude plugin list
claude plugin list --json
claude plugin details artemis-flutter-qa
```

- `list` shows `artemis-flutter-qa@artemis-flutter-qa`, version `1.0.0`, enabled.
- `list --json` gives its `installPath`, normally
  `~/.claude/plugins/cache/artemis-flutter-qa/artemis-flutter-qa/1.0.0`. The docs call this folder
  `<skill>`; inside Claude Code the skill calls it `${CLAUDE_PLUGIN_ROOT}`.
- `details` lists one skill, `flutter-qa`.
- In Claude Code, type `/` — `artemis-flutter-qa:flutter-qa` is listed.

Self-test (no device, no network), from any project root:

```
python -I -B -X utf8 -m unittest discover -s "<installPath>/tests"
```

Expected: `Ran 193 tests …` and `OK`.

## 5. Update, uninstall

```
claude plugin marketplace update artemis-flutter-qa
claude plugin update artemis-flutter-qa@artemis-flutter-qa
```

Restart Claude Code after an update. An update replaces the whole plugin folder, which is why the
plugin never keeps project data there: your `.qa/` profile, approvals, runs, evidence and reports
are in your project and are not touched.

```
claude plugin uninstall artemis-flutter-qa@artemis-flutter-qa
claude plugin marketplace remove artemis-flutter-qa
```

Check the installed version any time with `claude plugin list`.

## 6. ARTEMIS MCP servers (machine set-up, once)

The skill drives the device only through two ARTEMIS MCP servers: `artemis` (observation:
screenshots, hierarchy, `mobile_diagnose`) and `artemis-adb` (actions: tap, swipe, text, back,
launch). Install ARTEMIS (team build, with its own virtual environment), then register both at user
scope — never in a repository:

```
claude mcp add artemis -s user -e PYTHONUNBUFFERED=1 -e PYTHONPATH=<ARTEMIS_DIR> -- <PYTHON> -m mcp_server
claude mcp add artemis-adb -s user -e PYTHONPATH=<ARTEMIS_DIR> -- <PYTHON> -m artemis.mcp.adb_server
```

`<ARTEMIS_DIR>` is where ARTEMIS is installed on your machine; `<PYTHON>` is its virtual-environment
Python (`<ARTEMIS_DIR>\.venv\Scripts\python.exe` on Windows, `<ARTEMIS_DIR>/.venv/bin/python`
elsewhere). The same block as JSON: `<installPath>/templates/mcp.json`. No LLM key is used anywhere —
never add one.

Verify: `claude mcp list` shows both connected; in Claude Code ask *"Run mobile_diagnose."* — the
verdict must be `ready` or `degraded` (ignore LLM-credential findings).

## 7. Connect a device

One authorized Android device or running emulator: `adb devices -l` lists it in state `device`. With
several devices, Claude asks which one to use. The plugin never uses raw `adb shell input`; `adb`
is used read-only (device listing, `logcat`, `dumpsys package`).

## 8. Onboard your project

In your project root (a git repository):

1. `/artemis-flutter-qa:flutter-qa Onboard this project.` — Claude runs discovery and asks you which
   backend hosts are test environments and which are production.
2. Create the profile `.qa/project.toml` from `<installPath>/templates/project.toml` and check it with
   `python -I -B -X utf8 "<installPath>/scripts/qa_profile.py" check`.
3. Git-ignore the run folder named in the profile (`[runs] dir`, e.g. `qa/`).
4. Register your Business Logic / User Flow documents and test-case catalog, index them, get
   requirement statements approved, then run.

Every step, with expected output: `COLLEAGUE-QUICKSTART.md`. Hands-on checklist: `COLLEAGUE-TRIAL.md`.

## 9. Troubleshooting the install

| Symptom | Fix |
|---|---|
| `marketplace add` fails with an authentication error or hangs | run the `git ls-remote` check of section 2 and complete the sign-in; Claude Code cannot answer an interactive prompt |
| `Invalid marketplace source format` | use the exact `https://dev.azure.com/…/_git/artemis-flutter-qa` URL (no `file://`, no `.git`) |
| skill not listed after install | restart Claude Code; `claude plugin list` must show it enabled |
| self-test errors `[WinError 3] The system cannot find the path specified` in `copytree` | Windows path-length limit: the plugin cache path is too deep (a relocated `CLAUDE_CONFIG_DIR` in a deep folder). Use the default `~/.claude`, or enable Windows long paths |
| `artemis-adb` tools missing in the session | `/mcp` → `artemis-adb` → Reconnect, or restart Claude Code (section 6) |
