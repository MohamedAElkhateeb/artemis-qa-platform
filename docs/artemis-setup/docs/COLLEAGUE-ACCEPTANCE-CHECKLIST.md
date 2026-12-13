> **Superseded (2026-12-13):** this document comes from the former standalone `artemis-setup` repository.
> Install from the single `artemis-platform` marketplace instead: see `docs/INSTALL.md` at the
> repository root. Kept for history; the original text follows unchanged.

# Colleague trial — acceptance checklist

**Status: NOT RUN.** Every item below is `NOT RUN` until a colleague completes it
on their own machine. The maintainer's machine does not count.

Fill in:

- Colleague:
- Date:
- Windows version:
- Smart App Control (on / off / evaluation):
- Claude Code version:
- artemis-setup plugin version:
- ARTEMIS release tag / commit (from `/artemis-setup:verify`):
- artemis-flutter-qa version:

Result values: `PASS` / `FAIL` / `NOT RUN`. On a FAIL, add the exact message
or a screenshot. Never paste keys, tokens or `.env` contents.

| # | Item | How to check | Result |
|---|---|---|---|
| 1 | Marketplace access succeeded | `claude plugin marketplace add …/_git/artemis-setup` and `…/_git/artemis-flutter-qa` complete without errors | NOT RUN |
| 2 | Both plugins installed | `claude plugin list` shows `artemis-setup@artemis-setup` and `artemis-flutter-qa@artemis-flutter-qa` | NOT RUN |
| 3 | ARTEMIS source downloaded from the company repository | `/artemis-setup:check` → `installed.source` is `https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis` | NOT RUN |
| 4 | Release SHA verified | Setup did not report "Refusing to install an unexpected commit"; `/artemis-setup:verify` → `release commit matches state` and `uv.lock hash matches pin` PASS | NOT RUN |
| 5 | Python environment created successfully | `/artemis-setup:verify` → `venv python starts` PASS | NOT RUN |
| 6 | Dependencies installed successfully | `/artemis-setup:setup` finished without a `uv sync` error | NOT RUN |
| 7 | Both MCP servers registered | `/artemis-setup:verify` → `registration 'artemis'` and `registration 'artemis-adb'` present and matching | NOT RUN |
| 8 | Both MCP servers appear in Claude Code | after a restart, `/mcp` shows `artemis` and `artemis-adb` connected | NOT RUN |
| 9 | Required ARTEMIS tools available | `/artemis-setup:verify` → `smoke mcp:artemis` and `smoke mcp:artemis-adb` PASS; Claude can see `list_devices` and `mobile_get_device_state` | NOT RUN |
| 10 | Setup verification passes without an LLM key | no Gemini/LLM key was requested or configured, and every verify line is PASS | NOT RUN |
| 11 | A Flutter project `.env` is not loaded | open a Flutter project that has a `.env`, run `/artemis-setup:verify` there → `smoke env-isolation` PASS | NOT RUN |
| 12 | Existing unrelated MCP registrations preserved | other servers in `/mcp` are unchanged after setup | NOT RUN |
| 13 | No automatic phone wake or unlock | connect a **locked** phone; ARTEMIS does not wake or unlock it, and no settings change | NOT RUN |
| 14 | Android device detected after manual authorization | unlock the phone, accept "Allow USB debugging", then ask Claude to call `artemis-adb list_devices` → state `device` | NOT RUN |
| 15 | QA plugin can use ARTEMIS successfully | `/artemis-flutter-qa:flutter-qa` device gate passes and one screenshot is taken via `mobile_get_device_state` | NOT RUN |

Notes for the trial:

- Items 13–15 touch the colleague's own device, so the colleague runs them
  themselves.
- Items 13–15 need **one** authorized device. If several devices are connected,
  Claude asks which one to use and calls `select_device`.
- Trial acceptance is granted only when items 1–15 are PASS, signed by the
  colleague and the maintainer.

Sign-off — colleague: ________ maintainer: ________
