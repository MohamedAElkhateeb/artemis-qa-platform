# Onboarding: discovery, environment, source index (stages 2, 3, 5)

rules-version: 1

Goal: a valid project profile and a source index, built from what the repository shows and from the
user's answers — never from guesses. Everything here is read-only on the project's own files; the
only writes are inside the project package (`.qa/`, or `.qa/<app>/` in a monorepo), into folders the
user approved for this task.

Commands run from the project root with `python -I -B -X utf8 <skill>/scripts/<script>.py …`.

## Outputs

| File | Written by | Content |
|---|---|---|
| `<package>/index/discovery.json`, `discovery.md` | `discover_project.py` | compact inventory (N1) |
| `<package>/project.toml` | Claude, from `templates/project.toml` | the profile (stage 3) |
| `<package>/index/sources.json` | `index_sources.py` | section and ID index of the sources and catalogs (N2) |

None of them holds a secret, a `.env` value or a personal machine path.

## Stage 2 — project discovery

```
discover_project.py --root . --out <package>/index/discovery.json --md <package>/index/discovery.md
```

- Read `discovery.md`, not the repository tree. It lists, per app: framework (`flutter` or
  `react_native`), name, version, SDK and Flutter version (fvm) or React Native and Expo versions, Android
  application id and flavors, HTTP libraries and the capture adapter candidate, candidate backend hosts
  (with commented-out references counted separately), and route (Flutter) or screen (React Native) and
  endpoint counts; Flutter path dependencies are followed one level (`via_local_packages`).
- Project-wide it lists the Markdown documents (size, headings, ID prefixes), existing test-case
  catalog candidates (≥ 3 test-case IDs), `.env` files by **key name only**, existing `.qa` profiles,
  warnings, and one focused question about hosts.
- **Never read or print a `.env` value**, not even to "check" it. The script reads key names only.
- **Device pin warning (P4):** a `.env` that names `ARTEMIS_DEVICE_ID`, `ADB_DEVICE_SERIAL` or
  `ANDROID_SERIAL` can pin ARTEMIS to one device. Tell the user, and rely only on the device gate
  (`02-artemis-tools.md`); a pin is never proof of the target device.
- Several apps → one package per app (`.qa/<app>/`), and every later command takes `--app <app>`.
  Never pick an app on the user's behalf.
- The capture adapter candidate is a suggestion; `none` means API evidence cannot be captured and the
  user is told before any run.
- **React Native:** API evidence needs `react-native/artemisHttpLogger.js` (in this plugin) in the app's
  debug build. Never add it yourself: give the user the steps in `react-native/README.md`, and treat the
  capture as unproven until an ENV-CHECK capture shows API calls.

## Stage 3 — environment and configuration; draft profile

1. Copy `templates/project.toml` to `<package>/project.toml` and fill only what discovery proves:
   `app_id` (the application id), `display_name`, `capture.adapter`, `runs.dir`. For a React Native app
   add `framework = "react_native"` under `[project]` and set `capture.adapter = "rn_http"`; Flutter
   needs neither change (`pretty_dio`). `qa_profile.py check` refuses an adapter that does not match.
2. **Hosts: ask one focused question** — the `question_for_user` line from discovery, listing every
   candidate host — and wait. Ask which hosts are test environments (and their names), which are
   production, and which can be ignored (a CMS, an analytics host). Never classify a host yourself:
   an unanswered host stays out of the profile, and at run time an unknown host is a STOP.
   Commented-out hosts are listed too; the user decides about them.
3. Ask whether a non-default environment needs explicit approval per run
   (`requires_approval = true`); if unsure, set it to `true`.
4. Check: `qa_profile.py check [--app <app>]` must print `OK`. Then classify every candidate host:
   `qa_profile.py host <host>` → `PRODUCTION` (exit 4), `IGNORED`, `ENV:<name>`, `UNKNOWN` (exit 3).
   Show the user the table and fix the profile only from their answers.
5. `runs.dir` must be git-ignored before any run (`git check-ignore`). If it is not, tell the user;
   never edit `.gitignore` without their approval.
6. Credentials: record only the **names** of the environment variables (`credentials.env_vars`).
   Never ask for a value in the chat, and never create a secrets file inside the package until
   `git check-ignore` confirms it is excluded.
7. `account.description` describes the test account in words (role, data it holds) — no phone
   number, ID number, password or token.

## Stage 5 — source documentation and catalogs

1. Register each requirement source in `[sources] docs`: `id`, `kind` (`business_logic`,
   `user_flow`, `decisions`, `api`, `other`), `path` (a glob is allowed), `id_patterns` (regular
   expressions with `\b` boundaries for its statement IDs) and `status_hint`:
   - `unknown` — not yet known whether it is approved;
   - `observed` — written from code or a device walk-through; usable for steps, never for expected
     results.
   `approved` is never a hint: approval lives only in `<package>/approvals.md` (Gate 2, `04`/`05`).
2. Register an **existing catalog** in `[sources] catalogs` with its `tc_id_pattern`, `feature` and
   `read_only = true`. It is never edited; stage 11 is skipped for it and it is reviewed at stage 12.
3. Build the index:
   ```
   index_sources.py [--app <app>] --out <package>/index/sources.json
   ```
   Exit 1 = a listed path matches no file: fix the path from the user's answer, never by guessing.
   The summary shows sections and IDs per source; a source with 0 IDs either has no `id_patterns`
   or a pattern that does not match — ask, do not invent IDs.
4. From now on, **find text through the index, not by reading whole documents** (T1, T19):
   ```
   index_sources.py --index <package>/index/sources.json --lookup HRL-05 ORD-03
   ```
   Each line gives the source, the file, the deepest section that mentions the ID, its line range and
   the IDs that section cites. Read only that range (Read with offset and limit), plus the sections
   of the cited IDs when they matter. `(cited)` means the ID is mentioned there but defined elsewhere;
   `--defined-only` prints only the defining sections.
5. The index has no timestamps. Rebuild it when a source changes; section and first-line hashes show
   what changed (change detection, `06-requirements.md`).

## STOP conditions

- The profile check fails, `production_hosts` is empty, or the user has not answered the host
  question → no device work and no run.
- A source path or catalog path is missing → index exit 1; ask the user.
- A document would have to be edited to proceed → never; record the gap (`04-readiness-gate.md`).

## Changelog

| Date | Version | Change |
|---|---|---|
| 2026-12-10 | 1 | First version (M7). |
