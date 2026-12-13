# Copyright (c) 2026 ExProtectionProduects. All rights reserved.
# Proprietary — internal use only. See LICENSES.md at the repository root.

"""Repository gate for artemis-platform (standard library only, read-only).

Checks
  1. No forbidden file is tracked anywhere (.env, venvs, caches, traces, IPC data,
     screenshots, secrets files, local Claude settings) — same rules as the ARTEMIS gate.
  2. No secret and no personal machine path in any tracked text file outside
     components/artemis (the ARTEMIS gate covers the company changes inside it). Synthetic
     values in plugins/*/tests/ are listed as allowed, not hidden.
  3. No personal path in the messages of the monorepo's own (first-parent) commits.
  4. Licenses: Google LICENSE and third_party/mobile_use LICENSE/NOTICE identical to the
     upstream base; NOTICE-EXCP.md, LICENSES.md and each plugin's LICENSE present.
  5. Marketplace: every plugin entry points at a plugin.json with the same name.
  6. Release pin of artemis-setup: commit exists, its components/artemis tree and uv.lock hash
     match the pin, the tag (if present locally) resolves to the commit. Reports whether the
     current components/artemis still equals the pinned release.
  7. With --base <ref>: which components the branch changes.

Usage: python tools/check_monorepo.py [--base main]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ARTEMIS = "components/artemis"
UPSTREAM_BASE_KEY = ("upstream", "base_commit")
LICENSE_FILES = ("LICENSE", "third_party/mobile_use/LICENSE", "third_party/mobile_use/NOTICE")
TEST_ALLOW_PREFIXES = ("plugins/artemis-setup/tests/", "plugins/artemis-flutter-qa/tests/")
# Reviewed, non-personal hits in documentation: (path, label, substring of the line, reason).
DOC_ALLOW = [
    ("docs/artemis-flutter-qa/MAINTAINING.md", "personal Windows path", 'C:/Users/|/home/"',
     "a git grep search pattern that looks FOR personal paths"),
    ("plugins/artemis-setup/skills/setup/SKILL.md", "local ARTEMIS clone path", "such as one under `C:\\Tools\\artemis`",
     "example of an older manual install the user may have; no user name"),
]
COMPONENTS = {
    "artemis": "components/artemis/",
    "artemis-setup": "plugins/artemis-setup/",
    "artemis-flutter-qa": "plugins/artemis-flutter-qa/",
}


def git(*args: str, text: bool = True):
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=text,
                         encoding="utf-8" if text else None)
    return out


def load_component_gate():
    path = ROOT / ARTEMIS / "excp" / "scripts" / "check_forbidden_paths.py"
    spec = importlib.util.spec_from_file_location("excp_gate", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", help="compare with this ref and list the components changed")
    args = ap.parse_args(argv)
    gate = load_component_gate()
    fails: list[str] = []
    allowed: list[str] = []
    info: list[str] = []

    tracked = git("ls-files").stdout.splitlines()
    # 1. forbidden paths
    for path in tracked:
        for pattern, label in gate.FORBIDDEN_PATH_PATTERNS:
            if pattern.search(path) or pattern.search(path.split("/", 2)[-1] if path.startswith(ARTEMIS) else path):
                fails.append(f"{path}: forbidden {label} is tracked")
                break

    # 2. secrets / personal paths outside components/artemis
    scanned = 0
    for path in tracked:
        if path.startswith(ARTEMIS + "/") or path == "tools/check_monorepo.py":
            continue  # ARTEMIS: covered by its own gate; this file: holds the patterns
        try:
            text = (ROOT / path).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        scanned += 1
        for lineno, line in enumerate(text.splitlines(), 1):
            for pattern, label in gate.SECRET_PATTERNS + gate.PERSONAL_PATH_PATTERNS:
                if pattern.search(line):
                    hit = f"{path}:{lineno}: {label}"
                    doc_ok = [r for (ap, al, sub, r) in DOC_ALLOW if ap == path and al == label and sub in line]
                    if doc_ok:
                        allowed.append(f"{hit} — reviewed: {doc_ok[0]}")
                    elif path.startswith(TEST_ALLOW_PREFIXES):
                        allowed.append(f"{hit} (synthetic test value)")
                    else:
                        fails.append(hit)
    info.append(f"scanned {scanned} text files outside {ARTEMIS}")

    # 3. commit messages of the monorepo's own commits
    for row in git("log", "--first-parent", "--format=%H%x00%B%x1e").stdout.split("\x1e"):
        if not row.strip():
            continue
        sha, _, body = row.strip().partition("\x00")
        for pattern, label in gate.PERSONAL_PATH_PATTERNS + gate.SECRET_PATTERNS:
            if pattern.search(body):
                fails.append(f"commit {sha[:10]} message: {label}")

    # 4. licenses
    release = json.loads((ROOT / ARTEMIS / "excp" / "release.json").read_text(encoding="utf-8"))
    base = release.get("upstream", {}).get("base_commit") or ""
    for rel in LICENSE_FILES:
        ours = git("rev-parse", f"HEAD:{ARTEMIS}/{rel}").stdout.strip()
        theirs = git("rev-parse", f"{base}:{rel}").stdout.strip() if base else ""
        if not ours:
            fails.append(f"{ARTEMIS}/{rel}: missing")
        elif not theirs:
            fails.append(f"{ARTEMIS}/{rel}: upstream base {base[:10] or '?'} not available to compare")
        elif ours != theirs:
            fails.append(f"{ARTEMIS}/{rel}: differs from upstream {base[:10]}")
    for rel in (f"{ARTEMIS}/NOTICE-EXCP.md", "LICENSES.md", "docs/artemis-setup/LICENSE",
                "docs/artemis-flutter-qa/LICENSE"):
        if rel not in tracked:
            fails.append(f"{rel}: missing")

    # 5. marketplace
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    versions = {}
    for entry in market.get("plugins", []):
        manifest = ROOT / entry["source"] / ".claude-plugin" / "plugin.json"
        if not manifest.is_file():
            fails.append(f"marketplace: {entry['name']} -> {entry['source']} has no plugin.json")
            continue
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if data.get("name") != entry["name"]:
            fails.append(f"marketplace: {entry['name']} != plugin.json name {data.get('name')}")
        versions[entry["name"]] = data.get("version")
    info.append(f"marketplace '{market.get('name')}': {versions}; ARTEMIS {release.get('release')}")

    # 6. release pin
    pin = json.loads((ROOT / "plugins/artemis-setup/artemis-release.json").read_text(encoding="utf-8"))
    commit, subdir = pin.get("commit", ""), pin.get("subdir", "")
    if git("cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
        fails.append(f"pin: commit {commit} is not in this repository")
    else:
        tree = git("rev-parse", f"{commit}:{subdir}").stdout.strip()
        if tree != pin.get("subdir_tree"):
            fails.append(f"pin: {commit[:10]}:{subdir} is {tree}, pin says {pin.get('subdir_tree')}")
        blob = git("show", f"{commit}:{subdir}/uv.lock", text=False).stdout
        if hashlib.sha256(blob).hexdigest().upper() != pin.get("uv_lock_sha256", "").upper():
            fails.append("pin: uv.lock hash differs")
        tagged = git("rev-parse", "--verify", "--quiet", f"{pin.get('tag')}^{{commit}}").stdout.strip()
        if tagged and tagged != commit:
            fails.append(f"pin: tag {pin.get('tag')} -> {tagged}, pin says {commit}")
        info.append(f"pin tag {pin.get('tag')}: " + ("present locally" if tagged else "not present locally"))
        same = git("rev-parse", f"HEAD:{subdir}").stdout.strip() == pin.get("subdir_tree")
        info.append(f"{subdir} at HEAD {'equals' if same else 'DIFFERS FROM'} the pinned release tree"
                    + ("" if same else " (expected only while a new ARTEMIS release is in progress)"))

    # 7. components changed
    if args.base:
        changed = git("diff", "--name-only", f"{args.base}...HEAD").stdout.splitlines()
        touched = sorted({name for name, prefix in COMPONENTS.items()
                          for path in changed if path.startswith(prefix)})
        other = sorted({p.split("/")[0] for p in changed
                        if not any(p.startswith(x) for x in COMPONENTS.values())})
        info.append(f"changed since {args.base}: components={touched} other={other}")

    for line in info:
        print(f"INFO  {line}")
    for line in allowed:
        print(f"ALLOW {line}")
    for line in fails:
        print(f"FAIL  {line}")
    print("RESULT:", "FAIL" if fails else "PASS", f"({len(fails)} problem(s), {len(allowed)} allowed and listed)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
