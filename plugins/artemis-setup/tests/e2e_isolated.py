# Copyright (c) Mohamed A. Elkhateeb
# SPDX-License-Identifier: MIT. See LICENSE in this plugin.

"""Isolated end-to-end test of artemis_setup.py with the REAL claude, git and uv.

Nothing outside the work directory is changed:
  * ARTEMIS_SETUP_HOME  -> <work>/home
  * CLAUDE_CONFIG_DIR   -> <work>/claude-config (seeded with an unrelated server
                           and a foreign 'artemis' registration)
  * the real ~/.claude.json is hashed before and after and must be unchanged.

The source is a local clone of the artemis-platform monorepo (--artemis-repo; ARTEMIS
lives in the pin's subdir, components/artemis). Use a scratch clone: two local-only tags
and a branch are created there for the run and deleted afterwards:
  custom-e2e-a  -> --commit-a (the release candidate)
  custom-e2e-b  -> a throwaway commit on top of it (to exercise update/rollback)

No device is used: the servers start with ARTEMIS_KEEP_DEVICE_AWAKE=false and
only receive initialize + tools/list.

Usage:
  python tests/e2e_isolated.py --artemis-repo <path> --work <dir> [--json-out <file>]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import artemis_setup as setup_mod  # noqa: E402
SCRIPT = HERE.parent / "scripts" / "artemis_setup.py"
BASE_PIN = HERE.parent / "artemis-release.json"
FOREIGN = {
    "type": "stdio",
    "command": "C:\\legacy\\artemis\\.venv\\Scripts\\python.exe",
    "args": ["-m", "mcp_server"],
    "env": {"PYTHONPATH": "C:\\legacy\\artemis"},
}
UNRELATED = {"type": "stdio", "command": "C:\\some\\other\\server.exe", "args": ["--x"]}


def sha(path: Path) -> str:
    """Hash of the user-scope MCP servers (the live session may rewrite other keys)."""
    if not path.is_file():
        return "absent"
    servers = json.loads(path.read_text(encoding="utf-8")).get("mcpServers", {})
    return hashlib.sha256(json.dumps(servers, sort_keys=True).encode()).hexdigest().upper()


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()


class Runner:
    def __init__(self, work: Path):
        self.work = work
        self.steps: list[dict] = []
        self.env = dict(os.environ)
        self.env.update(
            {
                "ARTEMIS_SETUP_HOME": str(work / "home"),
                "CLAUDE_CONFIG_DIR": str(work / "claude-config"),
                "PYTHONUTF8": "1",
            }
        )
        for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
            self.env.pop(var, None)

    def setup_cli(self, *args: str, pin: Path, expect_ok: bool | None = True) -> dict:
        env = dict(self.env, ARTEMIS_SETUP_PIN_FILE=str(pin))
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--json", *args],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=3600,
            cwd=str(self.work),
        )
        try:
            result = json.loads(proc.stdout)
        except json.JSONDecodeError:
            result = {"ok": False, "error": (proc.stdout + proc.stderr)[-2000:]}
        return result

    def record(self, name: str, ok: bool, detail=None) -> None:
        self.steps.append({"step": name, "ok": bool(ok), "detail": detail})
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  {detail}" if detail and not ok else ""))

    def state(self) -> dict:
        path = self.work / "home" / "state.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    def servers(self) -> dict:
        cfg = self.work / "claude-config" / ".claude.json"
        return json.loads(cfg.read_text(encoding="utf-8")).get("mcpServers", {})


SUBDIR = json.loads(BASE_PIN.read_text(encoding="utf-8")).get("subdir", "")
PREFIX = f"{SUBDIR}/" if SUBDIR else ""


def make_pin(work: Path, repo: Path, tag: str, commit: str) -> Path:
    pin = json.loads(BASE_PIN.read_text(encoding="utf-8"))
    pin.update({"version": tag, "tag": tag, "commit": commit})
    if SUBDIR:
        pin["subdir_tree"] = git(repo, "rev-parse", f"{commit}:{SUBDIR}")
    lock = git(repo, "show", f"{commit}:{PREFIX}uv.lock")
    pin["uv_lock_sha256"] = hashlib.sha256(
        subprocess.run(
            ["git", "show", f"{commit}:{PREFIX}uv.lock"], cwd=repo, check=True,
            capture_output=True,
        ).stdout
    ).hexdigest().upper()
    assert lock  # non-empty
    path = work / f"pin-{tag}.json"
    path.write_text(json.dumps(pin, indent=2), encoding="utf-8")
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artemis-repo", type=Path, required=True)
    ap.add_argument("--commit-a", default="HEAD")
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args()

    repo = args.artemis_repo.resolve()
    work = args.work.resolve()
    if work.exists():
        setup_mod.remove_tree(work)
    (work / "claude-config").mkdir(parents=True)
    (work / "claude-config" / ".claude.json").write_text(
        json.dumps({"mcpServers": {"artemis": FOREIGN, "unrelated-keep": UNRELATED}}),
        encoding="utf-8",
    )
    real_cfg = Path.home() / ".claude.json"
    real_before = sha(real_cfg)

    commit_a = git(repo, "rev-parse", args.commit_a)
    start_branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    git(repo, "tag", "custom-e2e-a", commit_a)
    git(repo, "switch", "-q", "-c", "custom-e2e-tmp", commit_a)
    (repo / PREFIX / "artemis_custom" / "E2E-MARKER.txt").write_text("e2e throwaway commit\n", encoding="utf-8")
    git(repo, "add", f"{PREFIX}artemis_custom/E2E-MARKER.txt")
    git(repo, "-c", "user.name=e2e", "-c", "user.email=e2e@invalid", "commit", "-q", "-m", "e2e")
    commit_b = git(repo, "rev-parse", "HEAD")
    git(repo, "tag", "custom-e2e-b", commit_b)
    git(repo, "switch", "-q", start_branch)

    r = Runner(work)
    pin_a = make_pin(work, repo, "custom-e2e-a", commit_a)
    pin_b = make_pin(work, repo, "custom-e2e-b", commit_b)
    src = str(repo)
    try:
        res = r.setup_cli("check", pin=pin_a)
        prereq = res.get("prerequisites", {})
        r.record("check: prerequisites ready", prereq.get("ready"), prereq.get("missing"))
        r.record("check: foreign artemis detected",
                 res["registrations"]["artemis"]["present"]
                 and not res["registrations"]["artemis"]["ours"])

        res = r.setup_cli("plan", "--source", src, pin=pin_a)
        r.record("plan: artemis=conflict, artemis-adb=add",
                 res["registrations"]["artemis"]["action"] == "conflict"
                 and res["registrations"]["artemis-adb"]["action"] == "add")

        res = r.setup_cli("install", "--source", src, pin=pin_a)
        r.record("install without approval refuses conflict",
                 not res.get("ok") and "--replace-foreign" in res.get("error", ""), res.get("error"))
        r.record("…and installed nothing",
                 not (work / "home" / "releases").exists() and r.servers()["artemis"] == FOREIGN)

        bad_pin = json.loads(pin_a.read_text(encoding="utf-8"))
        bad_pin["commit"] = "0" * 40
        bad = work / "pin-bad.json"
        bad.write_text(json.dumps(bad_pin), encoding="utf-8")
        res = r.setup_cli("install", "--source", src, "--replace-foreign", pin=bad)
        r.record("install refuses a tag that does not match the pinned SHA",
                 not res.get("ok") and "Refusing to install an unexpected commit" in res.get("error", ""),
                 res.get("error"))
        r.record("…and registered nothing", r.servers()["artemis"] == FOREIGN)
        rel_root = work / "home" / "releases"
        r.record("…and left no release directory behind",
                 not rel_root.exists() or not any(rel_root.iterdir()),
                 [p.name for p in rel_root.iterdir()] if rel_root.exists() else None)

        if SUBDIR:
            bad_tree = json.loads(pin_a.read_text(encoding="utf-8"))
            bad_tree["subdir_tree"] = "0" * 40
            badt = work / "pin-bad-tree.json"
            badt.write_text(json.dumps(bad_tree), encoding="utf-8")
            res = r.setup_cli("install", "--source", src, "--replace-foreign", pin=badt)
            r.record("install refuses ARTEMIS source whose tree does not match the pin",
                     not res.get("ok") and "Refusing to install unexpected ARTEMIS source"
                     in res.get("error", ""), res.get("error"))
            r.record("…and registered nothing, left no release",
                     r.servers()["artemis"] == FOREIGN
                     and (not rel_root.exists() or not any(rel_root.iterdir())))

        res = r.setup_cli("install", "--source", src, "--replace-foreign", pin=pin_a)
        r.record("install --replace-foreign", res.get("ok"), res.get("error") or res.get("verify"))
        servers = r.servers()
        r.record("unrelated registration preserved", servers.get("unrelated-keep") == UNRELATED)
        r.record("both servers registered to the release venv",
                 all("releases" in servers.get(n, {}).get("command", "") for n in ("artemis", "artemis-adb")))
        r.record("registration env is device-safe",
                 all((servers.get(n, {}).get("env") or {}).get("ARTEMIS_KEEP_DEVICE_AWAKE") == "false"
                     for n in ("artemis", "artemis-adb")))
        r.record("release checkout is byte-exact (uv.lock hash matches pin)",
                 r.state().get("current", {}) and r.state()["current"]["uv_lock_sha256"]
                 == json.loads(pin_a.read_text(encoding="utf-8"))["uv_lock_sha256"])
        state = r.state()
        st_out = subprocess.run(["git", "status", "--porcelain"], cwd=state["current"]["path"],
                                capture_output=True, text=True).stdout.strip()
        r.record("installed checkout shows no changes, untracked included (QA device gate view)",
                 st_out == "", st_out[:300])
        r.record("foreign registration backed up",
                 state.get("foreign_backup", {}).get("artemis") == FOREIGN)

        res = r.setup_cli("install", "--source", src, pin=pin_a)
        r.record("second install is idempotent",
                 res.get("ok") and res.get("reused")
                 and res.get("registrations") == {"artemis": "kept", "artemis-adb": "kept"},
                 res.get("registrations"))

        res = r.setup_cli("verify", pin=pin_a)
        r.record("verify (full, with smoke)", res.get("ok"),
                 [c for c in res.get("checks", []) if not c["ok"]])
        r.record("verify ran the three smoke checks",
                 sum(1 for c in res.get("checks", []) if c["check"].startswith("smoke ")) == 3)
        if SUBDIR:
            r.record("verify checked the ARTEMIS source tree",
                     any(c["check"] == "ARTEMIS source tree matches pin" and c["ok"]
                         for c in res.get("checks", [])))

        res = r.setup_cli("update", "--source", src, pin=pin_b)
        r.record("update to second release", res.get("ok") and res.get("changed"),
                 res.get("error") or res.get("verify"))
        st = r.state()
        r.record("previous release kept for rollback",
                 (st.get("current") or {}).get("commit") == commit_b
                 and [p["commit"] for p in st.get("previous", [])][:1] == [commit_a])

        res = r.setup_cli("update", "--source", src, pin=pin_b)
        r.record("update again is a no-op", res.get("ok") and res.get("changed") is False)

        res = r.setup_cli("rollback", pin=pin_b)
        r.record("rollback to first release", res.get("ok"), res.get("error") or res.get("verify"))
        res = r.setup_cli("verify", pin=pin_b)
        r.record("verify after rollback passes, reports pin mismatch",
                 res.get("ok") and res.get("matches_plugin_pin") is False,
                 [c for c in res.get("checks", []) if not c["ok"]])

        res = r.setup_cli("uninstall", "--restore-foreign", pin=pin_b)
        servers = r.servers()
        r.record("uninstall removes ours and restores the foreign entry",
                 res.get("ok") and servers.get("artemis") == FOREIGN and "artemis-adb" not in servers
                 and servers.get("unrelated-keep") == UNRELATED, servers)
        r.record("uninstall deleted the releases", not (work / "home" / "releases").exists())
        r.record("data dir kept", (work / "home" / "data").exists())
    finally:
        git(repo, "tag", "-d", "custom-e2e-a")
        git(repo, "tag", "-d", "custom-e2e-b")
        git(repo, "branch", "-q", "-D", "custom-e2e-tmp")
        r.record("real ~/.claude.json mcpServers unchanged", sha(real_cfg) == real_before)

    ok = all(s["ok"] for s in r.steps)
    print("RESULT:", "PASS" if ok else "FAIL", f"({sum(s['ok'] for s in r.steps)}/{len(r.steps)})")
    if args.json_out:
        args.json_out.write_text(json.dumps({"ok": ok, "steps": r.steps}, indent=2, default=str),
                                 encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
