# artemis-setup — troubleshooting

Run `/artemis-setup:check` first; most answers are in its output.

| Symptom | Cause | Fix |
|---|---|---|
| `os error 4551` / "An Application Control policy has blocked this file" | Windows Smart App Control blocked an unsigned interpreter, usually a venv made from uv-managed Python | Install Python 3.13 from the Microsoft Store (or python.org) and re-run setup. The plugin only uses system Python. To force one: set `ARTEMIS_SETUP_PYTHON` to its `python.exe` before starting Claude Code. |
| "Missing prerequisites: Git / uv / Python" | Tool not installed or not on `PATH` | Install it (see `docs/INSTALL.md` at the repository root), restart Claude Code, run `check` again |
| "Tag artemis-custom-… resolves to …, but this plugin pins …" | The release tag on the server does not match the plugin's pinned commit | Do **not** work around it. Report it to the ARTEMIS maintainers; this is a release-integrity failure |
| "components/artemis at … is tree …, but this plugin pins …" | The ARTEMIS source in the tagged commit is not the reviewed release | Do **not** work around it. Report it; release-integrity failure |
| "uv.lock does not match the pinned SHA-256" | Same as above, for the dependency lock | Report it to the maintainers |
| "pins an unpublished release" | The plugin version was built before the release was published | Update the plugin: `claude plugin marketplace update artemis-platform` |
| git asks for credentials / clone fails | Network, proxy or a mistyped repository URL (the repository is public and needs no credentials) | Check `git ls-remote https://github.com/MohamedAElkhateeb/artemis-qa-platform`; it must print `refs/heads/main` |
| "Existing MCP registration(s) not created by artemis-setup" | You have an older `artemis` / `artemis-adb` entry | Let `/artemis-setup:setup` show it to you; approve the replacement if you want the custom release. It is backed up and can be restored with `/artemis-setup:uninstall` |
| `verify`: `registration '…' matches release` FAIL | The entry was edited by hand or by another tool | Run `/artemis-setup:setup` again (it re-registers its own entries) |
| `verify`: `smoke env-isolation` FAIL | A Flutter `.env` or an LLM key reached ARTEMIS | Report it — this is the ARTEMIS-CUSTOM-0003 / ARTEMIS-CUSTOM-0002 guarantee |
| Tools missing in Claude after setup | Claude Code has not reloaded MCP servers | Restart Claude Code or `/mcp` → reconnect `artemis` and `artemis-adb` |
| `list_devices` shows `unauthorized` | Phone not authorized for this PC | Unlock the phone and accept the "Allow USB debugging" prompt |
| `list_devices` shows several devices | More than one phone/emulator | Claude asks which one; it then calls `select_device` |
| Phone screen stays off / locked | By design: ARTEMIS never wakes or unlocks devices | Unlock it yourself before testing |

Files and locations:

| Path | Content |
|---|---|
| `%LOCALAPPDATA%\artemis-setup\releases\<tag>-<sha12>\` | Release checkout of the monorepo tag |
| `…\releases\<tag>-<sha12>\components\artemis\` | ARTEMIS source + `.venv` (the MCP servers run from here; `PYTHONPATH`) |
| `%LOCALAPPDATA%\artemis-setup\data\` | ARTEMIS data (`ARTEMIS_APP_DIR`): traces, screenshots |
| `%LOCALAPPDATA%\artemis-setup\state.json` | Installed / previous releases, backups of replaced registrations |
| `%LOCALAPPDATA%\artemis-setup\logs\artemis-setup.log` | One JSON line per install / register / rollback / uninstall |

Never send `.env` files, keys, tokens or the contents of `~/.claude.json` to
anyone while troubleshooting; `check` already redacts secret-looking values.
