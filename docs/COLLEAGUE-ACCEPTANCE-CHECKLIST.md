# Colleague acceptance checklist (Phase F)

Status: **NOT YET RUN.** This passes only after a real colleague machine
completes every line. The maintainer's own machine does not count.

Colleague: ________  Machine (Windows version): ________  Date: ________
Smart App Control: on / off / evaluation  Plugin version: ________  Release tag/commit: ________

## A. Install (device-free)

| # | Step | Expected | Result |
|---|---|---|---|
| A1 | `claude plugin marketplace add …/_git/artemis-setup` | marketplace added (Git Credential Manager sign-in if asked) | |
| A2 | `claude plugin install artemis-setup@artemis-setup`, restart Claude Code | `/artemis-setup:` commands appear | |
| A3 | `/artemis-setup:check` | prerequisites listed; nothing changed | |
| A4 | Missing prerequisite (if any) | Claude explains it and **asks** before anything is installed | |
| A5 | Existing `artemis`/`artemis-adb` entry (if any) | shown redacted; Claude **asks** before replacing | |
| A6 | `/artemis-setup:setup` | plan shown, then install PASS | |
| A7 | Install location | `%LOCALAPPDATA%\artemis-setup\releases\excp-1.0.0-<sha12>\.venv` exists; nothing in Program Files / project / temp | |
| A8 | Restart Claude Code, `/mcp` | `artemis` and `artemis-adb` connected; other servers unchanged | |
| A9 | `/artemis-setup:verify` | every line PASS | |
| A10 | No LLM key | no Gemini/LLM key was requested or created | |
| A11 | Open a Flutter project that has a `.env`, run `/artemis-setup:verify` there | `smoke env-isolation` PASS | |
| A12 | Run `/artemis-setup:setup` a second time | "kept" / reused; nothing re-downloaded | |

## B. First device contact (separate step; needs the colleague's go-ahead)

| # | Step | Expected | Result |
|---|---|---|---|
| B1 | No device connected → ask Claude to call `artemis-adb list_devices` | "No Android device is connected and ready…" | |
| B2 | Connect **one** phone, **locked** | phone is **not** woken or unlocked by ARTEMIS | |
| B3 | Unlock it yourself, accept USB debugging, `list_devices` | device listed, state `device`, `active` = its serial | |
| B4 | `mobile_get_device_state(view_type="screenshot")` | screenshot of the current screen | |
| B5 | Connect a second device (or emulator), `list_devices` | `active` null, reason asks to choose; Claude asks which device | |
| B6 | Unplug and re-plug the phone, call `get_ui_hierarchy` | works without `/mcp` reconnect | |

## C. Lifecycle

| # | Step | Expected | Result |
|---|---|---|---|
| C1 | `/artemis-setup:uninstall` (keep data) | our registrations removed; replaced ones restored if chosen | |
| C2 | `/artemis-setup:setup` again | clean reinstall PASS | |

Sign-off: colleague ________  maintainer ________
