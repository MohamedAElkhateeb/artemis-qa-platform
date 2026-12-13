# Installing ARTEMIS + Flutter QA for Claude Code (colleagues)

One marketplace, two plugins, one setup command. About 10 minutes, most of it downloads.
You do **not** need an LLM / Gemini key. Do not create one.

## 0. Before you start

| Requirement | Check with | If it is missing |
|---|---|---|
| Windows 10 or 11 | — | macOS / Linux are **not supported yet** (not tested) |
| Claude Code (CLI or desktop) | `claude --version` | install Claude Code |
| Git for Windows, signed in to Azure DevOps | `git --version` | <https://git-scm.com/download/win> |
| uv | `uv --version` | <https://docs.astral.sh/uv/getting-started/installation/> |
| A **system** Python 3.13 or 3.12 | `py -0p` | Microsoft Store "Python 3.13", or python.org |
| Android platform-tools (`adb`), for device testing later | `adb version` | Android SDK platform-tools |

Why a *system* Python: on PCs with Windows **Smart App Control** on, Windows blocks virtual
environments built from uv's own downloaded Python (error 4551). Setup always uses an installed
system Python.

Azure DevOps access: you need read access to
`https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform`.
Git Credential Manager signs you in the first time.

## 1. Add the marketplace and install both plugins

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform
claude plugin install artemis-setup@artemis-platform
claude plugin install artemis-flutter-qa@artemis-platform
```

Install both explicitly: the QA plugin does not pull in artemis-setup by itself. Restart Claude
Code.

If you installed either plugin earlier from the old separate marketplaces (`artemis-setup` or
`artemis-flutter-qa` marketplaces), remove those first so you do not have two copies:

```
claude plugin uninstall artemis-flutter-qa@artemis-flutter-qa
claude plugin marketplace remove artemis-flutter-qa
```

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

## 4. Restart and verify

Restart Claude Code (or `/mcp` → reconnect `artemis` and `artemis-adb`). Then:

```
/artemis-setup:verify
```

Every line must say PASS.

## 5. QA plugin: nothing to configure

The QA plugin uses exactly the server names setup registered (`artemis`, `artemis-adb`).
Its install reference (`references/01-install.md`, section "ARTEMIS and MCP") describes a manual
`claude mcp add`; **skip it** — setup already did this. Start QA with
`/artemis-flutter-qa:flutter-qa`.

## 6. First device check (separate step, your own device)

1. Connect **your own** Android phone by USB, or start an emulator.
   - Enable Developer options → USB debugging if it is off.
   - On the phone, approve **"Allow USB debugging?"** (the RSA fingerprint of this PC).
   - Nothing does this for you; device settings are never changed automatically.
2. **Unlock the phone yourself.** ARTEMIS never wakes or unlocks a device.
3. In Claude Code, ask: "call artemis-adb list_devices". Your device should show state `device`.
   If several devices are connected, Claude asks which one to use and calls `select_device`.

## Other commands

| Command | What it does |
|---|---|
| `/artemis-setup:update` | Install the release pinned by a newer plugin version (asks first; rolls back automatically on failure) |
| `/artemis-setup:rollback` | Go back to the previous release (asks first) |
| `/artemis-setup:uninstall` | Remove the registrations and releases (asks first; can restore what it replaced) |

Updates:

```
claude plugin marketplace update artemis-platform
claude plugin update artemis-setup@artemis-platform
claude plugin update artemis-flutter-qa@artemis-platform
```

Then run `/artemis-setup:update`.

Problems: `plugins/artemis-setup/docs/TROUBLESHOOTING.md`. Never paste keys, tokens, `.env`
contents or `~/.claude.json` into a chat or a ticket.
