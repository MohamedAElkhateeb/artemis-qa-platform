> **Superseded (2026-12-13):** this document comes from the former standalone `artemis-setup` repository.
> Install from the single `artemis-platform` marketplace instead: see `docs/INSTALL.md` at the
> repository root. Kept for history; the original text follows unchanged.

# Installing ARTEMIS for Claude Code (colleagues)

This takes about 10 minutes, most of it waiting for downloads. You do not need
an LLM / Gemini key. Do not create one.

## 0. Before you start

You need:

| Requirement | Check with | If it is missing |
|---|---|---|
| Windows 10 or 11 | — | macOS / Linux are **not supported yet** |
| Claude Code (CLI or desktop) | `claude --version` | install Claude Code |
| Git for Windows, signed in to Azure DevOps | `git --version` | <https://git-scm.com/download/win> |
| uv | `uv --version` | <https://docs.astral.sh/uv/getting-started/installation/> |
| A **system** Python 3.13 or 3.12 | `py -0p` | Microsoft Store "Python 3.13", or python.org |
| Android platform-tools (`adb`), for device testing later | `adb version` | Android SDK platform-tools |

Why a *system* Python: on PCs with Windows **Smart App Control** turned on,
Windows blocks virtual environments built from uv's own downloaded Python
(error 4551). The plugin always uses an installed system Python, so this works
either way.

Azure DevOps access: you must be able to clone
`https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis`
and `.../_git/artemis-setup`. Git Credential Manager signs you in the first
time.

## 1. Add the marketplace and install the plugin

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-setup
claude plugin install artemis-setup@artemis-setup
```

Restart Claude Code.

## 2. Check

In Claude Code, run:

```
/artemis-setup:check
```

It changes nothing. It lists what is installed, what is missing, and any
existing `artemis` / `artemis-adb` MCP registrations.

## 3. Set up

```
/artemis-setup:setup
```

Claude shows you the plan first. Then it:

1. downloads the pinned company ARTEMIS release to
   `%LOCALAPPDATA%\artemis-setup\releases\…` and checks its commit and lock
   file;
2. creates a private Python environment there. Nothing is installed globally;
3. runs a device-free self-test;
4. registers two MCP servers for your user: `artemis` and `artemis-adb`.

If you already have an `artemis` or `artemis-adb` registration that the plugin
did not create (for example an old manual install), Claude **asks you** before
replacing it. The old entry is backed up and can be restored.

## 4. Restart and verify

Restart Claude Code (or run `/mcp` and reconnect `artemis` and `artemis-adb`).
Then run:

```
/artemis-setup:verify
```

Every line must say PASS.

## 5. First device check (separate step)

1. Connect **your own** Android phone by USB, or start an emulator.
   - Enable Developer options → USB debugging if it is off.
   - On the phone, approve the **"Allow USB debugging?"** prompt (the RSA key
     fingerprint of this PC).
   - Nothing does this for you, and the device settings are never changed
     automatically.
2. **Unlock the phone yourself.** ARTEMIS never wakes or unlocks a device.
3. In Claude Code, ask: "call artemis-adb list_devices".

You should see your device with state `device`. If several devices are
connected, Claude asks which one to use.

## 6. QA plugin (separate install)

`artemis-flutter-qa` lives in its own marketplace. Install it separately; it is
**not** pulled in automatically by artemis-setup, and automatic cross-plugin
installation has not been verified.

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-flutter-qa
claude plugin install artemis-flutter-qa@artemis-flutter-qa
```

Restart Claude Code.

The QA plugin's install reference (section 2, "ARTEMIS and MCP") describes
registering `artemis` / `artemis-adb` by hand with `claude mcp add`. **Skip that
section.** `/artemis-setup:setup` already registered both servers under exactly
those names, which is what the QA plugin uses.

## Other commands

| Command | What it does |
|---|---|
| `/artemis-setup:update` | Install the release pinned by a newer plugin version (asks first; rolls back automatically on failure) |
| `/artemis-setup:rollback` | Go back to the previous release (asks first) |
| `/artemis-setup:uninstall` | Remove the registrations and releases (asks first; can restore what it replaced) |

To get plugin updates:

```
claude plugin marketplace update artemis-setup
claude plugin update artemis-setup@artemis-setup
```

Then run `/artemis-setup:update`.

Problems: see `plugins/artemis-setup/docs/TROUBLESHOOTING.md`.
