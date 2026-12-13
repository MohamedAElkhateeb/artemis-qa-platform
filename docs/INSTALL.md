# Installing ARTEMIS + Flutter QA for Claude Code (colleagues)

One marketplace, two plugins, one setup command. About 10 minutes, most of it downloads.
You do **not** need an LLM / Gemini key. Do not create one.

The only repository is **artemis-platform**. The former separate repositories (`artemis`,
`artemis-setup`, `artemis-flutter-qa`) were merged into it and deleted.

## 0. Before you start

| Requirement | Check with | If it is missing |
|---|---|---|
| Windows 10 or 11 | — | macOS / Linux are **not supported yet** (not tested) |
| Claude Code (CLI or desktop) | `claude --version` | install Claude Code |
| Git for Windows, signed in to Azure DevOps | `git --version` | <https://git-scm.com/download/win> |
| uv | `uv --version` | <https://docs.astral.sh/uv/getting-started/installation/> |
| A **system** Python 3.13 or 3.12 | `python --version` | Microsoft Store "Python 3.13", or python.org |
| Android platform-tools (`adb`), for device testing later | `adb version` | Android SDK platform-tools |

Why a *system* Python: on PCs with Windows **Smart App Control** on, Windows blocks virtual
environments built from uv's own downloaded Python (error 4551). Setup always uses an installed
system Python. (The Microsoft Store Python has no `py` launcher; `python --version` is the check.)

Azure DevOps access: you need read access to
`https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform`.
Sign in once in a terminal, because Claude Code cannot answer an interactive sign-in prompt:

```
git ls-remote https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform
```

It must print a `refs/heads/main` line. Git Credential Manager asks you to sign in the first time.

## 1. Add the marketplace and install both plugins

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform
claude plugin install artemis-setup@artemis-platform
claude plugin install artemis-flutter-qa@artemis-platform
```

Install both explicitly: the QA plugin does not pull in artemis-setup by itself. Restart Claude
Code.

If you installed either plugin earlier from the old separate marketplaces (`artemis-setup` or
`artemis-flutter-qa`), remove them so you do not have two copies. Their repositories no longer
exist, so updating them fails:

```
claude plugin marketplace list
claude plugin uninstall artemis-flutter-qa@artemis-flutter-qa
claude plugin marketplace remove artemis-flutter-qa
claude plugin uninstall artemis-setup@artemis-setup
claude plugin marketplace remove artemis-setup
```

Run only the lines for the marketplaces that `marketplace list` shows.

## 2. Check (changes nothing)

```
/artemis-setup:check
```

It lists what is installed, what is missing, and any existing `artemis` / `artemis-adb` MCP
registrations.

## 3. Set up

```
/artemis-setup:setup
```

Claude shows you the plan first. Then it:

1. downloads the pinned ARTEMIS release (tag `artemis-excp-1.0.0` of artemis-platform) to
   `%LOCALAPPDATA%\artemis-setup\releases\…`, and refuses to continue unless the commit, the
   `components/artemis` source tree and the `uv.lock` hash all match the plugin's pin;
2. creates a private Python environment there; nothing is installed globally;
3. runs a device-free self-test of both MCP servers (no LLM key, no device);
4. registers two MCP servers for your user: `artemis` and `artemis-adb`, with
   `ARTEMIS_KEEP_DEVICE_AWAKE=false`.

If you already have an `artemis` or `artemis-adb` registration the plugin did not create (for
example an old manual install), Claude **asks you** before replacing it. The old entry is backed
up and can be restored with `/artemis-setup:uninstall`.

## 4. Restart and verify both MCP servers

Restart Claude Code (or `/mcp` → reconnect `artemis` and `artemis-adb`). Then:

```
/artemis-setup:verify
```

Every line must say PASS. Then check that Claude Code itself connects to both servers:

```
claude mcp list
```

`artemis` and `artemis-adb` must both show as connected (in a session: `/mcp`). Optionally ask
Claude to "call `mobile_diagnose`": the verdict must be `ready` or `degraded`. Ignore any finding
about a missing Gemini / LLM key — it is not used.

## 5. QA plugin: nothing to configure

The QA plugin uses exactly the server names setup registered (`artemis`, `artemis-adb`). If its
install reference (`plugins/artemis-flutter-qa/references/01-install.md`, section "ARTEMIS and
MCP") describes a manual `claude mcp add`, **skip it** — setup already did this.

## 6. First device check (separate step, your own device)

1. Connect **your own** Android phone by USB, or start an emulator.
   - Enable Developer options → USB debugging if it is off.
   - On the phone, approve **"Allow USB debugging?"** (the RSA fingerprint of this PC).
   - Nothing does this for you; device settings are never changed automatically.
2. **Unlock the phone yourself.** ARTEMIS never wakes or unlocks a device.
3. In Claude Code, ask: "call artemis-adb list_devices". Your device should show state `device`.
   If several devices are connected, Claude asks which one to use and calls `select_device`.

## 7. Your first QA run on a Flutter project

Open Claude Code in the root of your Flutter project (a git repository), then:

```
/artemis-flutter-qa:flutter-qa
```

Claude never starts this skill on its own. The first time, it onboards the project, once:

1. read-only discovery of the project (apps, hosts, documents, `.env` files by key name only);
2. a project profile `.qa/project.toml` that **you** confirm — in particular which backend hosts are
   test environments and which are production (production is never tested);
3. the run folder (for example `qa/`) must be git-ignored before the first run; Claude asks before
   it edits `.gitignore`;
4. your Business Logic / User Flow documents and test-case catalog (with stable IDs), indexed, and
   the requirement statements approved by you.

Then each run: scope and mutations you approve (payment is never in scope), the device gate,
execution with screen and API evidence, and the QA report. Credentials are never typed into the
chat or files.

Step-by-step guide with the commands Claude runs and their expected output: sections C (onboarding),
D (execution), E (reports) and F (troubleshooting) of
[`docs/artemis-flutter-qa/COLLEAGUE-QUICKSTART.md`](artemis-flutter-qa/COLLEAGUE-QUICKSTART.md).
Its install sections (A–B) are replaced by this guide.

## Other commands

| Command | What it does |
|---|---|
| `/artemis-setup:update` | Install the release pinned by a newer plugin version (asks first; rolls back automatically on failure) |
| `/artemis-setup:rollback` | Go back to the previous release (asks first) |
| `/artemis-setup:uninstall` | Remove the registrations and releases (asks first; can restore what it replaced) |

## Update

```
claude plugin marketplace update artemis-platform
claude plugin update artemis-setup@artemis-platform
claude plugin update artemis-flutter-qa@artemis-platform
```

Restart Claude Code, then run `/artemis-setup:update`. Check the installed versions with
`claude plugin list`.

## Uninstall completely

1. `/artemis-setup:uninstall` — removes the `artemis` / `artemis-adb` registrations and the
   installed releases (asks first; it can restore registrations it replaced, and keeps the ARTEMIS
   data folder unless you ask to delete it).
2. Then remove the plugins and the marketplace:

   ```
   claude plugin uninstall artemis-flutter-qa@artemis-platform
   claude plugin uninstall artemis-setup@artemis-platform
   claude plugin marketplace remove artemis-platform
   ```

Your projects' `.qa/` profiles, runs and reports are in your projects and are not touched.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `marketplace add` fails with an authentication error or hangs | run the `git ls-remote` check of section 0 and complete the sign-in |
| `Invalid marketplace source format` | use the exact `https://dev.azure.com/…/_git/artemis-platform` URL (no `file://`, no `.git`) |
| a plugin or `/artemis-setup:…` command is not listed | restart Claude Code; `claude plugin list` must show both plugins enabled |
| `marketplace update` fails for `artemis-setup` or `artemis-flutter-qa` | that is an old, deleted marketplace: remove it (section 1) |
| errors about a path that cannot be found deep inside the plugin cache | Windows path-length limit: keep the default Claude Code config folder, or enable Windows long paths |
| setup, verify, MCP servers, devices | `plugins/artemis-setup/docs/TROUBLESHOOTING.md` |

Never paste keys, tokens, `.env` contents or `~/.claude.json` into a chat or a ticket.
