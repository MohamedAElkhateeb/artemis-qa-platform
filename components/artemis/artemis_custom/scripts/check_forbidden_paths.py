# Copyright (c) Mohamed A. Elkhateeb
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Release gate for the Custom ARTEMIS distribution (standard library only).

Checks the committed tree (``git ls-files``) and the custom changes since the
upstream base:

1. No forbidden files are tracked anywhere: ``.env`` files, virtualenvs,
   personal backups, scratch/trace/IPC output, live screenshots, secrets files.
2. Files changed or added by this distribution contain no API keys, tokens,
   Authorization headers or personal machine paths.
3. Licensing: LICENSE and third_party/mobile_use/{LICENSE,NOTICE} are present
   and unchanged from upstream; NOTICE-CUSTOM.md exists; every upstream (Google)
   file this distribution changed carries a "Modified by Mohamed A. Elkhateeb" notice; every new
   custom source file carries the custom Apache-2.0 header.
4. Every custom ARTEMIS patch listed in artemis_custom/release.json has its patch document.

Usage:
  python artemis_custom/scripts/check_forbidden_paths.py [--base upstream/main]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SELF = "artemis_custom/scripts/check_forbidden_paths.py"

FORBIDDEN_PATH_PATTERNS = [
    (re.compile(r"(^|/)\.env$"), ".env file"),
    (re.compile(r"(^|/)\.env\.(?!example$|sample$|template$)[^/]+$"), ".env.* file"),
    (re.compile(r"(^|/)\.venv/"), "virtual environment"),
    (re.compile(r"(^|/)venv/"), "virtual environment"),
    (re.compile(r"^backups/"), "personal backup"),
    (re.compile(r"^scratch/"), "scratch output"),
    (re.compile(r"^traces/"), "trace output"),
    (re.compile(r"(^|/)ipc/"), "IPC data"),
    (re.compile(r"(^|/)live_screenshot_[^/]*\.(jpg|jpeg|png)$"), "live device screenshot"),
    (re.compile(r"(^|/)mcp_(launch_debug|stderr)\.log$"), "MCP server log"),
    (re.compile(r"\.secrets\.json$"), "secrets file"),
    (re.compile(r"(^|/)credentials\.json$"), "credentials file"),
    (re.compile(r"(^|/)\.claude/settings\.local\.json$"), "local Claude settings"),
    (re.compile(r"(^|/)__pycache__/"), "Python cache"),
]

SECRET_PATTERNS = [
    (re.compile(r"AIza[0-9A-Za-z_\-]{35}"), "Google API key"),
    (re.compile(r"\bsk-ant-[0-9A-Za-z_\-]{20,}"), "Anthropic API key"),
    (re.compile(r"\bsk-(proj-)?[0-9A-Za-z]{32,}"), "OpenAI API key"),
    (re.compile(r"\bxai-[0-9A-Za-z]{32,}"), "xAI API key"),
    (re.compile(r"\bgh[pousr]_[0-9A-Za-z]{30,}"), "GitHub token"),
    (re.compile(r"(?i)authorization:\s*(bearer|basic)\s+[0-9A-Za-z._\-+/=]{16,}"), "auth header"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key"),
]

PERSONAL_PATH_PATTERNS = [
    (
        re.compile(r"(?i)\b[A-Z]:(?:\\{1,2}|/)Users(?:\\{1,2}|/)(?!<|%|\{|\$)[^\\/\s\"'`]+"),
        "personal Windows path",
    ),
    (re.compile(r"(?i)\bC:(?:\\{1,2}|/)Tools(?:\\{1,2}|/)artemis\b"), "local ARTEMIS clone path"),
    (re.compile(r"/home/(?!u/|user/|runner/|<)[a-z][a-z0-9_\-]+/"), "personal Linux path"),
    (re.compile(r"/Users/(?!<|user/|Shared/)[A-Za-z][A-Za-z0-9_\-]+/"), "personal macOS path"),
]

GOOGLE_HEADER = "Copyright 2026 Google LLC"
CUSTOM_HEADER = "Copyright (c) Mohamed A. Elkhateeb"
MODIFIED_NOTICE = "Modified by Mohamed A. Elkhateeb"
SOURCE_SUFFIXES = {".py", ".ps1", ".sh", ".yml", ".yaml"}
UNCHANGED_LICENSE_FILES = (
    "LICENSE",
    "third_party/mobile_use/LICENSE",
    "third_party/mobile_use/NOTICE",
)


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8"
    ).stdout


def changed_files(base: str) -> tuple[list[str], set[str]]:
    """Custom-changed files since the merge base, and which of them are new."""
    rows = git("diff", "--name-status", "--no-renames", f"{base}...HEAD").splitlines()
    changed, added = [], set()
    for row in rows:
        status, _, path = row.partition("\t")
        if status.startswith("D"):
            continue
        changed.append(path)
        if status.startswith("A"):
            added.add(path)
    return changed, added


def scan_text(path: str, patterns) -> list[str]:
    try:
        text = (ROOT / path).read_text(encoding="utf-8")
    except (UnicodeDecodeError, FileNotFoundError):
        return []
    problems = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for pattern, label in patterns:
            if pattern.search(line):
                problems.append(f"{path}:{lineno}: {label}")
    return problems


def check(base: str) -> list[str]:
    problems: list[str] = []
    tracked = git("ls-files").splitlines()
    for path in tracked:
        for pattern, label in FORBIDDEN_PATH_PATTERNS:
            if pattern.search(path):
                problems.append(f"{path}: forbidden {label} is tracked")

    changed, added = changed_files(base)
    for path in changed:
        if path == SELF:
            continue
        problems += [f"{p} (secret)" for p in scan_text(path, SECRET_PATTERNS)]
        problems += [f"{p}" for p in scan_text(path, PERSONAL_PATH_PATTERNS)]

    for path in UNCHANGED_LICENSE_FILES:
        if not (ROOT / path).is_file():
            problems.append(f"{path}: required license file is missing")
        elif path in changed:
            problems.append(f"{path}: upstream license/notice file was modified")
    if not (ROOT / "NOTICE-CUSTOM.md").is_file():
        problems.append("NOTICE-CUSTOM.md: missing")

    for path in changed:
        if Path(path).suffix not in SOURCE_SUFFIXES:
            continue
        try:
            head = "\n".join((ROOT / path).read_text(encoding="utf-8").splitlines()[:30])
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        if path in added:
            if CUSTOM_HEADER not in head and GOOGLE_HEADER not in head:
                problems.append(f"{path}: new custom file lacks the custom Apache-2.0 header")
        elif GOOGLE_HEADER in head and MODIFIED_NOTICE not in head:
            problems.append(
                f"{path}: modified upstream file lacks a 'Modified by Mohamed A. Elkhateeb' notice"
            )

    release = ROOT / "artemis_custom" / "release.json"
    if release.is_file():
        data = json.loads(release.read_text(encoding="utf-8"))
        for patch in data.get("patches", []):
            doc = ROOT / patch.get("document", "")
            if not patch.get("document") or not doc.is_file():
                problems.append(
                    f"artemis_custom/release.json: patch {patch.get('id')} has no document"
                )
    else:
        problems.append("artemis_custom/release.json: missing")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Custom ARTEMIS forbidden-path and notice gate")
    parser.add_argument("--base", default="upstream/main", help="upstream base ref")
    args = parser.parse_args(argv)
    problems = check(args.base)
    for problem in problems:
        print(f"FAIL  {problem}")
    print("RESULT:", "FAIL" if problems else "PASS", f"({len(problems)} problem(s))")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
