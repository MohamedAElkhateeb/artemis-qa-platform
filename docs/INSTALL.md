# Installing ARTEMIS + ARTEMIS QA (Flutter and React Native) for Claude Code

One marketplace, two plugins, one setup command. About 10 minutes, most of it downloads.
You do **not** need an LLM / Gemini key. Do not create one.

Arabic version: [INSTALL.ar.md](INSTALL.ar.md) (دليل التثبيت بالعربي).

Where to type what: commands that start with `claude`, `git`, `uv`, `python` or `adb` run in a
**terminal** (PowerShell or Command Prompt). Commands that start with `/` (for example
`/artemis-setup:setup`) are typed **inside a Claude Code session**.

Everything comes from one public repository, <https://github.com/MohamedAElkhateeb/artemis-qa-platform>, which is also the Claude Code
marketplace `artemis-platform`. No account, access request or sign-in is needed.

## 0. Before you start

Only the Claude Code CLI has to be there first. For Git, uv, Python and `adb`, `/artemis-setup:setup`
lists what is missing and, after one yes from you, installs it with winget and puts `adb` on `PATH`
(including an `adb` that the Android SDK already has). The table is for installing them yourself.

| Requirement | Check with | If it is missing |
|---|---|---|
| Windows 10 or 11 | — | macOS / Linux are **not supported yet** (not tested) |
| Claude Code **CLI** — required, also if you use Claude Desktop | `claude --version` | section 0.1 |
| Git for Windows | `git --version` | <https://git-scm.com/download/win> |
| uv | `uv --version` | <https://docs.astral.sh/uv/getting-started/installation/> |
| A **system** Python 3.13 or 3.12 | `python --version` | Microsoft Store "Python 3.13", or <https://www.python.org/downloads/windows/> |
| Android platform-tools (`adb`) on `PATH`, for device testing | `adb version` | section 0.2 |

Why a *system* Python: on PCs with Windows **Smart App Control** on, Windows blocks virtual
environments built from uv's own downloaded Python (error 4551). Setup always uses an installed
system Python. (The Microsoft Store Python has no `py` launcher; `python --version` is the check.)

Optional network check (the repository is public, so no sign-in is asked):

```
git ls-remote https://github.com/MohamedAElkhateeb/artemis-qa-platform
```

It must print a `refs/heads/main` line.

### 0.1 Claude Code CLI (required)

The `claude` command must work in a terminal, **even if you normally use Claude Desktop**:

- every installation, update and uninstall command in this guide is a `claude …` terminal command;
- `/artemis-setup:setup` itself runs `claude mcp add-json … --scope user` to register the two MCP
  servers. Without the CLI, `/artemis-setup:check` reports ``Claude Code CLI (`claude`) is not on PATH.``
  and setup stops.

Check in a new terminal:

```
claude --version
```

If the command is not recognized, install Claude Code with the official guide
<https://code.claude.com/docs/en/setup> (on Windows for example `winget install Anthropic.ClaudeCode`),
close and reopen the terminal, and run `claude --version` again.

### 0.2 Android platform-tools (`adb`)

`adb` is needed for device testing: the QA plugin's device gate and API capture call `adb`, and both
find it only through `PATH`. (`/artemis-setup:check` only warns when it is missing; ARTEMIS itself
installs without it.) `/artemis-setup:setup` offers both steps below: it adds the Android SDK's
`platform-tools` to your user `PATH`, or installs `Google.PlatformTools` with winget.

1. **Get it.**
   - If Android Studio or the Flutter Android toolchain is installed, you already have it, normally
     in `%LOCALAPPDATA%\Android\Sdk\platform-tools`.
   - Otherwise download the official **SDK Platform-Tools for Windows** from
     <https://developer.android.com/tools/releases/platform-tools>
     (direct file: <https://dl.google.com/android/repository/platform-tools-latest-windows.zip>).
     Extract the zip to a permanent folder, for example `%LOCALAPPDATA%\Android\`; it contains a
     `platform-tools` folder with `adb.exe`.
2. **Add that `platform-tools` folder to your user `PATH`** — either Start → "Edit environment
   variables for your account" → `Path` → New → the folder, or in PowerShell (no admin needed; set
   `$dir` to your folder):

   ```
   $dir = "$env:LOCALAPPDATA\Android\Sdk\platform-tools"
   $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
   [Environment]::SetEnvironmentVariable("Path", "$userPath;$dir", "User")
   ```

3. Close and reopen the terminal **and restart Claude Code** (programs read `PATH` when they start).
4. Check:

   ```
   adb version
   adb devices
   ```

   `adb version` prints the version; `adb devices` prints `List of devices attached` (the phone is
   connected in section 6).

## 1. Add the marketplace and install both plugins

```
claude plugin marketplace add https://github.com/MohamedAElkhateeb/artemis-qa-platform
claude plugin install artemis-setup@artemis-platform
claude plugin install artemis-qa@artemis-platform
```

Install both explicitly: the QA plugin does not pull in artemis-setup by itself. Restart Claude
Code.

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

1. downloads the pinned ARTEMIS release (tag `artemis-custom-1.1.0` of artemis-platform) to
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
install reference (`plugins/artemis-qa/references/01-install.md`, section "ARTEMIS and
MCP") describes a manual `claude mcp add`, **skip it** — setup already did this.

## 6. First device check (separate step, your own device)

1. On **your own** Android phone, turn on USB debugging (once; official guide:
   <https://developer.android.com/studio/debug/dev-options>):
   - Settings → About phone → tap **Build number** seven times → Developer options are enabled;
   - Settings → (System →) Developer options → turn on **USB debugging** (the menu location varies
     by manufacturer).
2. Connect the phone by USB (or start an emulator). On the phone, approve **"Allow USB debugging?"**
   for this PC (the RSA fingerprint of this PC). Nothing does this for you; device settings are never
   changed automatically.
3. In a terminal: `adb devices`. Your phone must be listed with state `device`:
   - `unauthorized` → unlock the phone and accept the "Allow USB debugging?" prompt (replug the
     cable if it does not appear);
   - `offline` or not listed → replug the cable, try a data cable or another USB port, check that
     USB debugging is still on.
4. **Unlock the phone yourself.** ARTEMIS never wakes or unlocks a device.
5. In Claude Code, ask: "call artemis-adb list_devices". Your device should show state `device`.
   If several devices are connected, Claude asks which one to use and calls `select_device`.

## 7. Your first QA run on a Flutter or React Native project

**Before the first run — your app build must log HTTP.** Install on the phone a debug / test build
of your app that logs every HTTP call through **PrettyDioLogger** (package `pretty_dio_logger`) to
logcat, with request headers and bodies on.

Why: the QA plugin collects **API evidence** by reading the device log (logcat) and parsing
PrettyDioLogger's output, and it **detects the backend environment** the build talks to from those
calls — that is how a build that calls production is stopped before testing. Without it
(`capture.adapter = "none"`) there is no API evidence and no environment detection, and a test run
cannot be created.

How to check:

1. In the project: `pretty_dio_logger` is in `pubspec.yaml`, and a `PrettyDioLogger` interceptor is
   added to the `Dio` client in the build you install.
2. On the phone: open the app and use a screen that calls the backend, then in a terminal:

   ```
   adb logcat -d -s flutter | findstr /C:"Request" /C:"Response"
   ```

   You must see PrettyDioLogger lines such as `╔╣ Request ║ GET` and `╔╣ Response ║ … Status: 200`
   (the frame characters may look different in the Windows console). No lines → the logger is not
   active in this build. The log can contain tokens: never paste it into a chat or a ticket.
3. During onboarding, Claude's discovery lists the capture adapter `pretty_dio` for your app, and
   the environment check at the start of a run (ENV-CHECK) must show calls.

**React Native app:** the build must include the ARTEMIS HTTP logger instead. Copy
`plugins/artemis-qa/react-native/artemisHttpLogger.js` into the app, call
`if (__DEV__) installArtemisHttpLogger();` in `index.js` (in an Expo app, after the import of `expo` or
`expo-router/entry`), and set `framework = "react_native"` and `capture.adapter = "rn_http"` in the
profile. It covers `fetch()` and axios, including Expo's native `fetch()`. Full steps and the check
command: `plugins/artemis-qa/react-native/README.md`.

Then open Claude Code in the root of your app project (a git repository) and run:

```
/artemis-qa:mobile-qa
```

Claude never starts this skill on its own. The first time, it onboards the project, once:

1. read-only discovery of the project (apps, hosts, documents, `.env` files by key name only);
2. a project profile `.qa/project.toml` that **you** confirm — in particular which backend hosts are
   test environments and which are production (production is never tested);
3. the run folder (for example `qa/`) must be git-ignored before the first run; Claude asks before
   it edits `.gitignore`;
4. your Business Logic / User Flow documents and test-case catalog (with stable IDs), indexed, and
   the requirement statements approved by you. What these documents are and how to write them:
   [`WRITING-USER-FLOW-AND-BUSINESS-LOGIC.md`](WRITING-USER-FLOW-AND-BUSINESS-LOGIC.md).

Then each run: scope and mutations you approve (payment is never in scope), the device gate,
execution with screen and API evidence, and the QA report. Credentials are never typed into the
chat or files.

Step-by-step guide with the commands Claude runs and their expected output: sections C (onboarding),
D (execution), E (reports) and F (troubleshooting) of
[`docs/artemis-qa/COLLEAGUE-QUICKSTART.md`](artemis-qa/COLLEAGUE-QUICKSTART.md).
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
claude plugin update artemis-qa@artemis-platform
```

Restart Claude Code, then run `/artemis-setup:update`. Check the installed versions with
`claude plugin list`.

## Uninstall completely

1. `/artemis-setup:uninstall` — removes the `artemis` / `artemis-adb` registrations and the
   installed releases (asks first; it can restore registrations it replaced, and keeps the ARTEMIS
   data folder unless you ask to delete it).
2. Then remove the plugins and the marketplace:

   ```
   claude plugin uninstall artemis-qa@artemis-platform
   claude plugin uninstall artemis-setup@artemis-platform
   claude plugin marketplace remove artemis-platform
   ```

Your projects' `.qa/` profiles, runs and reports are in your projects and are not touched.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `claude` is not recognized as a command | the Claude Code CLI is not installed or not on `PATH`: section 0.1 |
| `marketplace add` fails or hangs | run the `git ls-remote` check of section 0; check your network or proxy (the repository is public and needs no sign-in) |
| `Invalid marketplace source format` | use the exact URL `https://github.com/MohamedAElkhateeb/artemis-qa-platform` |
| a plugin or `/artemis-setup:…` command is not listed | restart Claude Code; `claude plugin list` must show both plugins enabled |
| errors about a path that cannot be found deep inside the plugin cache | Windows path-length limit: keep the default Claude Code config folder, or enable Windows long paths |
| `adb` is not recognized as a command | install platform-tools and add its folder to `PATH`, reopen the terminal and restart Claude Code: section 0.2 |
| `adb devices` shows `unauthorized`, `offline` or nothing | section 6, step 3 |
| QA finds no API calls / `capture adapter "none"` | the installed build does not log through PrettyDioLogger (Flutter) or the ARTEMIS HTTP logger (React Native): section 7 |
| setup, verify, MCP servers, devices | `plugins/artemis-setup/docs/TROUBLESHOOTING.md` |

Never paste keys, tokens, `.env` contents or `~/.claude.json` into a chat or a ticket.
