# Copyright (c) Mohamed A. Elkhateeb
# SPDX-License-Identifier: MIT. See LICENSE in this plugin.

"""artemis-setup — install, register and verify the custom ARTEMIS release.

Standard library only; runs with any Python >= 3.9. Windows first.

Subcommands
  check      read-only: prerequisites, install state, existing MCP registrations,
             and the fixes for anything missing
  prepare    install the missing prerequisites with winget and/or add Android
             platform-tools to the user PATH (only the items passed; needs the
             user's explicit yes first)
  plan       read-only: exactly what `install` would do
  install    clone the pinned release of the artemis-platform monorepo, verify the
             commit, the ARTEMIS source tree (components/artemis) and the uv.lock hash,
             create the venv, register both MCP servers (user scope), verify
  register   (re)register the current release with Claude Code
  verify     device-free verification of the installed + registered release
  update     install the release pinned by this plugin version, keep the old one
  rollback   switch back to the previous installed release
  uninstall  remove our registrations and installed releases

Safety
  * Installs Git, Python, uv or platform-tools, or changes the user PATH, only through
    `prepare`, and only the items named on its command line.
  * A tool installed but not on PATH yet (a fresh winget install, the Android SDK's
    platform-tools) is found in its usual folder, so setup needs no restart before
    installing ARTEMIS.
  * Never touches an Android device: no adb shell, no mobile_diagnose fixes,
    no device probe, no emulator launch. Servers start with
    ARTEMIS_KEEP_DEVICE_AWAKE=false.
  * Never replaces an MCP registration it does not own unless
    --replace-foreign is given (the original is backed up and can be restored).
  * Never prints secrets; never needs an LLM key.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PIN = PLUGIN_ROOT / "artemis-release.json"
SERVER_NAMES = ("artemis", "artemis-adb")
SERVER_MODULES = {"artemis": "mcp_server", "artemis-adb": "artemis.mcp.adb_server"}
MIN_PYTHON = (3, 12)
COMPLETE_MARKER = ".artemis-setup-complete"
SAFE_ENV = {
    "PYTHONUNBUFFERED": "1",
    "ARTEMIS_KEEP_DEVICE_AWAKE": "false",
    "ARTEMIS_HELPER_AUTO_INSTALL": "false",
}
APP_CONTROL_HINT = (
    "Windows blocked the interpreter (Smart App Control / Application Control, "
    "os error 4551). Use a system Python from python.org or the Microsoft Store "
    "(pass --python <path to python.exe>) — uv-managed Python venvs are blocked "
    "on machines with Smart App Control enabled."
)


class SetupError(Exception):
    """A step failed; the message says what the user must do."""


# --------------------------------------------------------------------------- #
# Environment and paths
# --------------------------------------------------------------------------- #


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def install_root() -> Path:
    override = os.environ.get("ARTEMIS_SETUP_HOME")
    if override:
        return Path(override).expanduser().resolve()
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / "artemis-setup"
    return Path.home() / ".local" / "share" / "artemis-setup"


def validate_root(root: Path) -> None:
    """Refuse locations the release must never be installed to."""
    text = str(root).lower()
    forbidden = []
    for var in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "SystemRoot"):
        val = os.environ.get(var)
        if val:
            forbidden.append((Path(val).resolve(), f"{var} directory"))
    forbidden.append(((Path.home() / ".claude").resolve(), "Claude Code config/plugin cache"))
    if os.environ.get("ARTEMIS_SETUP_ALLOW_TEMP") != "1":
        forbidden.append((Path(tempfile.gettempdir()).resolve(), "temporary directory"))
    for base, label in forbidden:
        try:
            root.resolve().relative_to(base)
        except ValueError:
            continue
        raise SetupError(f"Refusing to install under the {label}: {root}")
    if "plugins" in text and "cache" in text:
        raise SetupError(f"Refusing to install inside a plugin cache: {root}")
    cwd = Path.cwd().resolve()
    if (cwd / "pubspec.yaml").exists():
        try:
            root.resolve().relative_to(cwd)
        except ValueError:
            pass
        else:
            raise SetupError(f"Refusing to install inside the Flutter project {cwd}")


def releases_dir(root: Path) -> Path:
    return root / "releases"


def data_dir(root: Path) -> Path:
    return root / "data"


def state_path(root: Path) -> Path:
    return root / "state.json"


def venv_python(release: Path) -> Path:
    if os.name == "nt":
        return release / ".venv" / "Scripts" / "python.exe"
    return release / ".venv" / "bin" / "python"


def claude_config_path() -> Path:
    cfg_dir = os.environ.get("CLAUDE_CONFIG_DIR")
    if cfg_dir:
        return Path(cfg_dir) / ".claude.json"
    return Path.home() / ".claude.json"


#: winget package ids used by `prepare` (all published in microsoft/winget-pkgs).
WINGET_IDS = {
    "python": "Python.Python.3.13",
    "uv": "astral-sh.uv",
    "git": "Git.Git",
    "adb": "Google.PlatformTools",
}


def _is_windows() -> bool:
    return os.name == "nt"


def _env_path(var: str, *parts: str) -> Path | None:
    base = os.environ.get(var)
    return Path(base, *parts) if base else None


def known_locations(name: str) -> list[Path]:
    """Where Windows installers put a tool, for when it is not (yet) on PATH."""
    if not _is_windows():
        return []
    links = _env_path("LOCALAPPDATA", "Microsoft", "WinGet", "Links", f"{name}.exe")
    home = Path.home()
    found: list[Path | None] = []
    if name == "uv":
        found = [links, home / ".local" / "bin" / "uv.exe", home / ".cargo" / "bin" / "uv.exe"]
    elif name == "adb":
        found = [
            _env_path("ANDROID_HOME", "platform-tools", "adb.exe"),
            _env_path("ANDROID_SDK_ROOT", "platform-tools", "adb.exe"),
            _env_path("LOCALAPPDATA", "Android", "Sdk", "platform-tools", "adb.exe"),
            links,
        ]
    elif name == "git":
        found = [
            _env_path("ProgramFiles", "Git", "cmd", "git.exe"),
            _env_path("LOCALAPPDATA", "Programs", "Git", "cmd", "git.exe"),
        ]
    elif name == "python":
        for version in ("313", "312"):
            found += [
                _env_path("LOCALAPPDATA", "Programs", "Python", f"Python{version}", "python.exe"),
                _env_path("ProgramFiles", f"Python{version}", "python.exe"),
            ]
    elif name == "py":
        found = [
            _env_path("LOCALAPPDATA", "Programs", "Python", "Launcher", "py.exe"),
            _env_path("WINDIR", "py.exe"),
        ]
    elif name == "winget":
        found = [_env_path("LOCALAPPDATA", "Microsoft", "WindowsApps", "winget.exe")]
    return [p for p in found if p]


def find_tool(name: str, env_var: str | None = None) -> tuple[str | None, bool]:
    """(path, on_path). An override or PATH first, then the tool's usual install folders."""
    override = os.environ.get(env_var) if env_var else None
    if override:
        return override, True
    found = shutil.which(name)
    if found:
        return found, True
    for candidate in known_locations(name):
        if candidate.is_file():
            return str(candidate), False
    return None, False


def tool_path(name: str, env_var: str) -> str | None:
    return find_tool(name, env_var)[0]


def run(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: float = 600,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    full_env.setdefault("GIT_TERMINAL_PROMPT", "0")
    if cmd and str(cmd[0]).endswith(".py"):
        # Tool overrides (ARTEMIS_SETUP_CLAUDE / _UV / _GIT) may be Python scripts.
        cmd = [sys.executable, *cmd]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            env=full_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as exc:
        if getattr(exc, "winerror", None) == 4551 or "4551" in str(exc):
            raise SetupError(f"{APP_CONTROL_HINT} ({cmd[0]})") from exc
        raise SetupError(f"Cannot run {cmd[0]}: {exc}") from exc
    if check and proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip()[-1500:]
        raise SetupError(f"Command failed ({proc.returncode}): {' '.join(cmd[:4])} …\n{tail}")
    return proc


def remove_tree(path: Path) -> None:
    """Delete a directory tree, including git's read-only object files on Windows."""
    import stat

    if not path.exists():
        return

    def _retry(func, target, _exc):
        os.chmod(target, stat.S_IWRITE)
        func(target)

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_retry)
    else:  # pragma: no cover - Python < 3.12
        shutil.rmtree(path, onerror=_retry)
    if path.exists():
        raise SetupError(f"Could not delete {path}; close programs using it and retry.")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def load_pin(path: Path | None = None) -> dict[str, Any]:
    pin_path = Path(os.environ.get("ARTEMIS_SETUP_PIN_FILE") or path or DEFAULT_PIN)
    pin = json.loads(pin_path.read_text(encoding="utf-8"))
    for key in ("version", "repository", "tag", "commit", "uv_lock_sha256", "servers"):
        if key not in pin:
            raise SetupError(f"Release pin {pin_path} lacks '{key}'")
    subdir = str(pin.get("subdir") or "").strip("/")
    if subdir and (Path(subdir).is_absolute() or ".." in Path(subdir).parts):
        raise SetupError(f"Release pin {pin_path} has an invalid subdir: {subdir}")
    pin["subdir"] = subdir
    pin["_pin_file"] = str(pin_path)
    return pin


def project_dir(checkout: Path, subdir: str | None) -> Path:
    """The ARTEMIS project (pyproject.toml, uv.lock, .venv) inside a release checkout.

    The monorepo keeps ARTEMIS under ``components/artemis``; an empty subdir means the
    checkout itself is the ARTEMIS project (the layout of the standalone artemis repo).
    """
    return checkout / subdir if subdir else checkout


def pin_is_published(pin: dict[str, Any]) -> bool:
    return bool(re.fullmatch(r"[0-9a-f]{40}", str(pin.get("commit", ""))))


def release_dir_for(root: Path, pin: dict[str, Any]) -> Path:
    return releases_dir(root) / f"{pin['tag']}-{str(pin['commit'])[:12]}"


# --------------------------------------------------------------------------- #
# State
# --------------------------------------------------------------------------- #


def load_state(root: Path) -> dict[str, Any]:
    path = state_path(root)
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"schema": 1, "current": None, "previous": [], "foreign_backup": {}, "history": []}


def save_state(root: Path, state: dict[str, Any]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    tmp = state_path(root).with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.replace(tmp, state_path(root))


def log_event(root: Path, state: dict[str, Any], event: str, **facts: Any) -> None:
    entry = {"at": now(), "event": event, **facts}
    state.setdefault("history", []).append(entry)
    logs = root / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    with open(logs / "artemis-setup.log", "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")


# --------------------------------------------------------------------------- #
# Prerequisites
# --------------------------------------------------------------------------- #


def _version_of(cmd: list[str]) -> str | None:
    try:
        proc = run(cmd, timeout=60)
    except SetupError:
        return None
    if proc.returncode != 0:
        return None
    return (proc.stdout or proc.stderr).strip().splitlines()[0] if (proc.stdout or proc.stderr) else ""


def python_version(python: str) -> tuple[int, int] | None:
    try:
        proc = run([python, "-c", "import sys; print('%d.%d' % sys.version_info[:2])"], timeout=60)
    except SetupError:
        return None
    if proc.returncode != 0:
        return None
    try:
        major, minor = proc.stdout.strip().split(".")
        return int(major), int(minor)
    except ValueError:
        return None


def find_system_python(uv: str | None, supported: list[str]) -> str | None:
    """A system (non uv-managed) CPython in the supported range, newest first."""
    override = os.environ.get("ARTEMIS_SETUP_PYTHON")
    if override:
        return override
    if uv:
        for version in supported:
            proc = run(
                [uv, "python", "find", "--python-preference", "only-system", version], timeout=60
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip().splitlines()[-1]
    launcher = find_tool("py")[0] if _is_windows() else None
    if launcher:
        for version in supported:
            proc = run([launcher, f"-{version}", "-c", "import sys; print(sys.executable)"],
                       timeout=60)
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
    for candidate in known_locations("python"):
        if candidate.is_file():
            ver = python_version(str(candidate))
            if ver and f"{ver[0]}.{ver[1]}" in supported:
                return str(candidate)
    return None


def smart_app_control_state() -> str:
    if os.name != "nt":
        return "not-windows"
    proc = None
    try:
        proc = run(
            [
                "reg",
                "query",
                r"HKLM\SYSTEM\CurrentControlSet\Control\CI\Policy",
                "/v",
                "VerifiedAndReputablePolicyState",
            ],
            timeout=30,
        )
    except SetupError:
        return "unknown"
    match = re.search(r"VerifiedAndReputablePolicyState\s+REG_DWORD\s+0x([0-9a-f]+)", proc.stdout)
    if not match:
        return "unknown"
    return {0: "off", 1: "on", 2: "evaluation"}.get(int(match.group(1), 16), "unknown")


def prerequisites(pin: dict[str, Any]) -> dict[str, Any]:
    git, git_on_path = find_tool("git", "ARTEMIS_SETUP_GIT")
    uv, uv_on_path = find_tool("uv", "ARTEMIS_SETUP_UV")
    claude = tool_path("claude", "ARTEMIS_SETUP_CLAUDE")
    adb, adb_on_path = find_tool("adb", "ARTEMIS_SETUP_ADB")
    winget = find_tool("winget", "ARTEMIS_SETUP_WINGET")[0]
    supported = list(pin.get("python", {}).get("supported", ["3.13", "3.12"]))
    python = find_system_python(uv, supported)
    facts: dict[str, Any] = {
        "os": f"{platform.system()} {platform.release()}",
        "windows": _is_windows(),
        "git": {"path": git, "version": _version_of([git, "--version"]) if git else None},
        "uv": {"path": uv, "version": _version_of([uv, "--version"]) if uv else None},
        "claude": {"path": claude, "version": _version_of([claude, "--version"]) if claude else None},
        # `adb version` only reads the host binary version; it never talks to a device.
        "adb": {"path": adb, "version": _version_of([adb, "version"]) if adb else None},
        "python": {"path": python, "version": None, "supported": supported},
        "smart_app_control": smart_app_control_state(),
        "winget": winget,
        "not_on_path": [
            name for name, path, on_path in (
                ("git", git, git_on_path), ("uv", uv, uv_on_path), ("adb", adb, adb_on_path)
            ) if path and not on_path
        ],
    }
    if python:
        ver = python_version(python)
        facts["python"]["version"] = f"{ver[0]}.{ver[1]}" if ver else None
    missing = []
    if not facts["windows"]:
        missing.append(
            "Windows: only Windows is supported and tested; macOS/Linux are not available yet."
        )
    if not git:
        missing.append("Git: install Git for Windows (https://git-scm.com/download/win).")
    if not uv:
        missing.append("uv: install uv (https://docs.astral.sh/uv/getting-started/installation/).")
    if not claude:
        missing.append("Claude Code CLI (`claude`) is not on PATH.")
    if not python or not facts["python"]["version"]:
        missing.append(
            "Python " + " or ".join(supported) + ": install a system CPython "
            "(python.org or Microsoft Store). uv-managed Python is not used because "
            "Smart App Control blocks its virtual environments."
        )
    elif tuple(int(x) for x in facts["python"]["version"].split(".")) < MIN_PYTHON:
        missing.append(f"Python {facts['python']['version']} is too old (need >= 3.12).")
    warnings = []
    fixes: list[dict[str, Any]] = []
    if facts["windows"]:
        if not git:
            fixes.append({"tool": "git", "do": "install", "winget": WINGET_IDS["git"]})
        if not python or not facts["python"]["version"] or any("too old" in m for m in missing):
            fixes.append({"tool": "python", "do": "install", "winget": WINGET_IDS["python"]})
        if not uv:
            fixes.append({"tool": "uv", "do": "install", "winget": WINGET_IDS["uv"]})
    if not adb:
        warnings.append(
            "adb (Android platform-tools) was not found. Installing ARTEMIS works without "
            "it, but device testing needs it."
        )
        if facts["windows"]:
            fixes.append({"tool": "adb", "do": "install", "winget": WINGET_IDS["adb"]})
    elif not adb_on_path:
        folder = str(Path(adb).parent)
        links = _env_path("LOCALAPPDATA", "Microsoft", "WinGet", "Links")
        if links and Path(folder) == links:
            warnings.append("adb was just installed with winget; it is on PATH after a restart.")
        else:
            warnings.append(f"adb is installed in {folder} but that folder is not on PATH.")
            fixes.append({"tool": "adb", "do": "add_to_path", "dir": folder})
    for fix in fixes:
        fix["automatic"] = bool(winget) if fix["do"] == "install" else facts["windows"]
    facts["missing"] = missing
    facts["warnings"] = warnings
    facts["fixes"] = fixes
    facts["ready"] = not missing
    return facts


# --------------------------------------------------------------------------- #
# Preparing prerequisites (only with the user's yes)
# --------------------------------------------------------------------------- #


def append_to_path(current: str, new_dir: str) -> str | None:
    """`current` with `new_dir` appended, or None when it is already there.

    Every existing entry is kept exactly as it was, in the same order."""
    wanted = new_dir.strip().rstrip("\\/").lower()
    for entry in current.split(";"):
        if entry.strip().strip('"').rstrip("\\/").lower() == wanted:
            return None
    if not current:
        return new_dir
    return current + ("" if current.endswith(";") else ";") + new_dir


def add_to_user_path(new_dir: str) -> bool:
    """Append `new_dir` to the user's PATH (HKCU\\Environment). True when it changed."""
    if not _is_windows():
        raise SetupError("Changing PATH is only supported on Windows.")
    import ctypes
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ | winreg.KEY_WRITE
    ) as key:
        try:
            current, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            current, kind = "", winreg.REG_EXPAND_SZ
        merged = append_to_path(str(current), new_dir)
        if merged is None:
            return False
        if kind not in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
            kind = winreg.REG_EXPAND_SZ
        winreg.SetValueEx(key, "Path", 0, kind, merged)
    # Tell running programs (Explorer, new terminals) that the environment changed.
    result = ctypes.c_ulong()
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 0x2, 5000,
                                             ctypes.byref(result))
    os.environ["PATH"] = os.environ.get("PATH", "") + os.pathsep + new_dir
    return True


def winget_install(winget: str, tool: str) -> dict[str, Any]:
    cmd = [winget, "install", "--id", WINGET_IDS[tool], "--exact", "--source", "winget",
           "--accept-package-agreements", "--accept-source-agreements",
           "--disable-interactivity", "--silent"]
    if tool == "python":
        cmd += ["--scope", "user"]
    proc = run(cmd, timeout=1800)
    tail = (proc.stdout or proc.stderr or "").strip().splitlines()[-3:]
    return {"tool": tool, "winget": WINGET_IDS[tool], "returncode": proc.returncode, "tail": tail}


def cmd_prepare(args: argparse.Namespace) -> dict[str, Any]:
    pin = load_pin()
    before = prerequisites(pin)
    if not before["windows"]:
        raise SetupError("prepare is only supported on Windows.")
    wanted = [t.strip() for t in (args.install or "").split(",") if t.strip()]
    unknown = [t for t in wanted if t not in WINGET_IDS]
    if unknown:
        raise SetupError(f"Unknown tool(s) for --install: {', '.join(unknown)}.")
    actions: list[dict[str, Any]] = []
    todo = {f["tool"] for f in before["fixes"] if f["do"] == "install"}
    if wanted:
        if not before["winget"]:
            raise SetupError("winget is not available; install the tools by hand (see `check`).")
        for tool in wanted:
            if tool not in todo:
                actions.append({"tool": tool, "skipped": "already installed"})
                continue
            print(f"Installing {tool} with winget ({WINGET_IDS[tool]}) ...", file=sys.stderr,
                  flush=True)
            actions.append(winget_install(before["winget"], tool))
    if args.add_adb_to_path:
        fix = next((f for f in prerequisites(pin)["fixes"] if f["do"] == "add_to_path"), None)
        if fix:
            changed = add_to_user_path(fix["dir"])
            actions.append({"tool": "adb", "added_to_user_path": fix["dir"], "changed": changed})
        else:
            actions.append({"tool": "adb", "skipped": "nothing to add to PATH"})
    after = prerequisites(pin)
    return {
        "command": "prepare",
        "ok": after["ready"],
        "actions": actions,
        "prerequisites": after,
        "next": "Run plan and install now; tools installed a moment ago are found in their "
                "install folders. Restart Claude Code once, after install.",
    }


# --------------------------------------------------------------------------- #
# Claude Code registrations
# --------------------------------------------------------------------------- #


def read_registrations() -> dict[str, Any]:
    """User-scope MCP servers from Claude Code's config (read-only)."""
    path = claude_config_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SetupError(f"Cannot read Claude Code config {path}: {exc}") from exc
    servers = data.get("mcpServers") or {}
    return {k: v for k, v in servers.items() if isinstance(v, dict)}


def expected_registration(root: Path, release: Path) -> dict[str, dict[str, Any]]:
    python = str(venv_python(release))
    env = dict(SAFE_ENV)
    env["PYTHONPATH"] = str(release)
    env["ARTEMIS_APP_DIR"] = str(data_dir(root))
    return {
        name: {"type": "stdio", "command": python, "args": ["-m", module], "env": dict(env)}
        for name, module in SERVER_MODULES.items()
    }


def is_ours(entry: dict[str, Any] | None, root: Path) -> bool:
    if not entry:
        return False
    command = str(entry.get("command", ""))
    try:
        Path(command).resolve().relative_to(releases_dir(root).resolve())
        return True
    except (ValueError, OSError):
        return False


def registration_plan(root: Path, release: Path) -> dict[str, dict[str, Any]]:
    existing = read_registrations()
    wanted = expected_registration(root, release)
    plan = {}
    for name in SERVER_NAMES:
        current = existing.get(name)
        if current is None:
            action = "add"
        elif current == wanted[name]:
            action = "keep"
        elif is_ours(current, root):
            action = "replace-own"
        else:
            action = "conflict"
        plan[name] = {"action": action, "current": redact(current), "wanted": wanted[name]}
    return plan


def redact(entry: dict[str, Any] | None) -> dict[str, Any] | None:
    """Hide values of env vars that look secret before printing a registration."""
    if not entry:
        return entry
    out = json.loads(json.dumps(entry))
    for key in list((out.get("env") or {}).keys()):
        if re.search(r"KEY|TOKEN|SECRET|PASSWORD|AUTH", key, re.IGNORECASE):
            out["env"][key] = "<redacted>"
    for key in list((out.get("headers") or {}).keys()):
        out["headers"][key] = "<redacted>"
    return out


def claude_cli() -> str:
    claude = tool_path("claude", "ARTEMIS_SETUP_CLAUDE")
    if not claude:
        raise SetupError("Claude Code CLI (`claude`) is not on PATH.")
    return claude


def claude_remove(name: str) -> None:
    run([claude_cli(), "mcp", "remove", name, "--scope", "user"], timeout=120)
    if name in read_registrations():
        raise SetupError(f"Could not remove the MCP registration '{name}'.")


def claude_add(name: str, entry: dict[str, Any]) -> None:
    proc = run(
        [claude_cli(), "mcp", "add-json", name, json.dumps(entry), "--scope", "user"],
        timeout=120,
    )
    if proc.returncode != 0 or read_registrations().get(name) != entry:
        tail = (proc.stderr or proc.stdout or "").strip()[-800:]
        raise SetupError(f"Registering '{name}' failed: {tail}")


def apply_registrations(
    root: Path, release: Path, state: dict[str, Any], replace_foreign: bool
) -> dict[str, str]:
    plan = registration_plan(root, release)
    conflicts = [n for n, p in plan.items() if p["action"] == "conflict"]
    if conflicts and not replace_foreign:
        raise SetupError(
            "Existing MCP registration(s) not created by artemis-setup: "
            + ", ".join(conflicts)
            + ". Show them to the user (`check`), and only with their explicit approval "
            "re-run with --replace-foreign (the originals are backed up and can be "
            "restored with `uninstall --restore-foreign`)."
        )
    existing = read_registrations()
    done = {}
    for name in SERVER_NAMES:
        action = plan[name]["action"]
        if action == "keep":
            done[name] = "kept"
            continue
        if action == "conflict":
            state.setdefault("foreign_backup", {})[name] = existing[name]
        if action in ("conflict", "replace-own"):
            claude_remove(name)
        claude_add(name, plan[name]["wanted"])
        done[name] = {"add": "added", "replace-own": "updated", "conflict": "replaced"}[action]
    return done


# --------------------------------------------------------------------------- #
# Release installation
# --------------------------------------------------------------------------- #


def clone_release(pin: dict[str, Any], source: str, target: Path) -> None:
    git = tool_path("git", "ARTEMIS_SETUP_GIT")
    if not git:
        raise SetupError("Git is not installed.")
    if target.exists():
        remove_tree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            git,
            "-c",
            "advice.detachedHead=false",
            "clone",
            "--quiet",
            # Byte-exact checkout: Git for Windows defaults to core.autocrlf=true, which
            # would rewrite uv.lock (and every script) with CRLF and break the hash pin.
            "--config",
            "core.autocrlf=false",
            "--config",
            "core.eol=lf",
            "--depth",
            "1",
            "--branch",
            pin["tag"],
            "--single-branch",
            source,
            str(target),
        ],
        timeout=900,
        check=True,
    )
    # The completion marker lives in the checkout; keep it out of `git status` so tools that
    # inspect the installed ARTEMIS (e.g. the QA plugin's device gate) see an unmodified tree.
    exclude = target / ".git" / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    with open(exclude, "a", encoding="utf-8") as handle:
        handle.write(f"\n/{COMPLETE_MARKER}\n")
    head = run([git, "rev-parse", "HEAD"], cwd=target, check=True).stdout.strip()
    if head != pin["commit"]:
        remove_tree(target)
        raise SetupError(
            f"Tag {pin['tag']} resolves to {head}, but this plugin pins {pin['commit']}. "
            "Refusing to install an unexpected commit."
        )
    subdir = pin.get("subdir") or ""
    if subdir:
        tree = run([git, "rev-parse", f"HEAD:{subdir}"], cwd=target).stdout.strip()
        if pin.get("subdir_tree") and tree != pin["subdir_tree"]:
            remove_tree(target)
            raise SetupError(
                f"{subdir} at {head} is tree {tree or 'missing'}, but this plugin pins "
                f"{pin['subdir_tree']}. Refusing to install unexpected ARTEMIS source."
            )
    lock = project_dir(target, subdir) / "uv.lock"
    if not lock.is_file() or sha256_file(lock) != pin["uv_lock_sha256"].upper():
        remove_tree(target)
        raise SetupError("uv.lock does not match the pinned SHA-256. Refusing to install.")


# --------------------------------------------------------------------------- #
# Progress
# --------------------------------------------------------------------------- #


def log_path(root: Path) -> Path:
    return root / "install.log"


def progress(root: Path | None, message: str) -> None:
    """One progress line on stderr and in <install root>\\install.log."""
    line = f"[{_dt.datetime.now().strftime('%H:%M:%S')}] {message}"
    print(line, file=sys.stderr, flush=True)
    if root is None:
        return
    try:
        root.mkdir(parents=True, exist_ok=True)
        with open(log_path(root), "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def download_estimate(lock: Path) -> dict[str, Any] | None:
    """Packages and approximate download size of the runtime dependencies on Windows x64.

    Read from uv.lock (wheel sizes it records). None when it cannot be worked out."""
    try:
        import tomllib
    except ImportError:  # Python < 3.11
        return None
    try:
        data = tomllib.loads(lock.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    packages = {p.get("name"): p for p in data.get("package", [])}
    roots = [p for p in packages.values()
             if p.get("source", {}).get("editable") == "." or p.get("source", {}).get("virtual") == "."]
    if not roots:
        return None
    other_os = re.compile(r"sys_platform == '(linux|darwin)'|platform_system == '(Linux|Darwin)'")

    def deps(package: dict[str, Any]) -> list[str]:
        return [d["name"] for d in package.get("dependencies", [])
                if not other_os.search(d.get("marker", "") or "")]

    seen: set[str] = set()
    stack = deps(roots[0])
    while stack:
        name = stack.pop()
        if name in seen or name not in packages:
            continue
        seen.add(name)
        stack.extend(deps(packages[name]))
    total = 0
    for name in seen:
        size = 0
        for wheel in packages[name].get("wheels", []):
            file = wheel.get("url", "").rsplit("/", 1)[-1]
            if "win_amd64" in file and ("cp313" in file or "abi3" in file):
                size = wheel.get("size", 0)
                break
            if file.endswith("none-any.whl"):
                size = wheel.get("size", 0)
        total += size
    return {"packages": len(seen), "mb": round(total / 1_000_000)}


def run_with_progress(
    cmd: list[str], *, cwd: Path, env: dict[str, str], timeout: float, root: Path, label: str,
    every: float = 30,
) -> None:
    """Run a long command; its output goes to install.log, with a line every `every` seconds."""
    import time

    full_env = dict(os.environ)
    full_env.update(env)
    if cmd and str(cmd[0]).endswith(".py"):
        cmd = [sys.executable, *cmd]
    root.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with open(log_path(root), "a", encoding="utf-8", errors="replace") as log:
        try:
            proc = subprocess.Popen(
                cmd, cwd=str(cwd), env=full_env, stdout=log, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as exc:
            if getattr(exc, "winerror", None) == 4551 or "4551" in str(exc):
                raise SetupError(f"{APP_CONTROL_HINT} ({cmd[0]})") from exc
            raise SetupError(f"Cannot run {cmd[0]}: {exc}") from exc
        while True:
            try:
                code = proc.wait(timeout=every)
                break
            except subprocess.TimeoutExpired:
                elapsed = time.monotonic() - start
                if elapsed > timeout:
                    proc.kill()
                    proc.wait()
                    raise SetupError(f"{label} took longer than {int(timeout // 60)} minutes.")
                log.flush()
                progress(root, f"{label}: still running ({int(elapsed // 60)}m{int(elapsed % 60):02d}s)")
    if code != 0:
        try:
            tail = log_path(root).read_text(encoding="utf-8", errors="replace")[-1500:]
        except OSError:
            tail = ""
        raise SetupError(f"Command failed ({code}): {' '.join(map(str, cmd[:4]))} …\n{tail}")


def build_venv(release: Path, python: str, root: Path | None = None) -> None:
    uv = tool_path("uv", "ARTEMIS_SETUP_UV")
    if not uv:
        raise SetupError("uv is not installed.")
    cmd = [uv, "sync", "--locked", "--no-dev", "--python", python]
    env = {
        "UV_PROJECT_ENVIRONMENT": str(release / ".venv"),
        "UV_PYTHON_PREFERENCE": "only-system",
        "UV_PYTHON_DOWNLOADS": "never",
        "UV_NO_PROGRESS": "1",
    }
    if root is None:
        run(cmd, cwd=release, env=env, timeout=1800, check=True)
    else:
        run_with_progress(cmd, cwd=release, env=env, timeout=3600, root=root,
                          label="Installing Python libraries")
    py = venv_python(release)
    proc = run([str(py), "-c", "import sys; print(sys.version)"], timeout=120)
    if proc.returncode != 0:
        raise SetupError(f"The new virtual environment does not start: {proc.stderr[-800:]}")


def smoke(release: Path, root: Path, timeout: float = 180) -> dict[str, Any]:
    # Releases up to excp-1.0.0 keep the smoke test under excp/; later releases use artemis_custom/.
    script = release / "artemis_custom" / "scripts" / "smoke_mcp.py"
    if not script.is_file():
        script = release / "excp" / "scripts" / "smoke_mcp.py"
    if not script.is_file():
        raise SetupError(f"Release has no smoke script: {script}")
    py = str(venv_python(release))
    data_dir(root).mkdir(parents=True, exist_ok=True)
    proc = run(
        [
            py,
            str(script),
            "--python",
            py,
            "--root",
            str(release),
            "--app-dir",
            str(data_dir(root)),
            "--timeout",
            str(int(timeout)),
            "--json",
        ],
        cwd=release,
        timeout=timeout * 4,
    )
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "error": (proc.stderr or proc.stdout)[-1500:], "checks": []}


# --------------------------------------------------------------------------- #
# Verification
# --------------------------------------------------------------------------- #


def verify(root: Path, pin: dict[str, Any] | None = None, run_smoke: bool = True) -> dict:
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    state = load_state(root)
    current = state.get("current")
    add("installed release recorded", current is not None, str(current and current["tag"]))
    if current is None:
        return {"ok": False, "checks": checks}
    release = Path(current["path"])
    add("release directory exists", release.is_dir(), str(release))
    py = venv_python(release)
    proc = None
    try:
        proc = run([str(py), "-c", "import sys; print(sys.version)"], timeout=120)
        add("venv python starts", proc.returncode == 0, (proc.stdout or proc.stderr).strip()[:80])
    except SetupError as exc:
        add("venv python starts", False, str(exc))
    git = tool_path("git", "ARTEMIS_SETUP_GIT")
    if git and release.is_dir():
        head = run([git, "rev-parse", "HEAD"], cwd=release).stdout.strip()
        add("release commit matches state", head == current["commit"], head)
        dirty = run([git, "status", "--porcelain", "--untracked-files=no"], cwd=release)
        add("release tree unmodified", dirty.stdout.strip() == "", dirty.stdout.strip()[:200])
        if current.get("subdir") and current.get("subdir_tree"):
            tree = run([git, "rev-parse", f"HEAD:{current['subdir']}"], cwd=release).stdout.strip()
            add("ARTEMIS source tree matches pin", tree == current["subdir_tree"], tree)
    lock = release / "uv.lock"
    add(
        "uv.lock hash matches pin",
        lock.is_file() and sha256_file(lock) == current["uv_lock_sha256"].upper(),
    )
    # Informational only: after a deliberate rollback the installed release is older
    # than the plugin's pin, which is not a failure.
    pinned_match = None if pin is None else current["commit"] == pin["commit"]
    regs = read_registrations()
    wanted = expected_registration(root, release)
    for name in SERVER_NAMES:
        entry = regs.get(name)
        add(f"registration '{name}' present", entry is not None, str(claude_config_path()))
        if entry is not None:
            add(
                f"registration '{name}' matches release",
                entry == wanted[name],
                json.dumps(redact(entry))[:300] if entry != wanted[name] else "",
            )
            env = entry.get("env") or {}
            add(
                f"registration '{name}' keeps devices asleep",
                str(env.get("ARTEMIS_KEEP_DEVICE_AWAKE", "")).lower() == "false",
            )
            leaked = [k for k in env if re.search(r"API_KEY|TOKEN|SECRET", k, re.IGNORECASE)]
            add(f"registration '{name}' carries no LLM keys", not leaked, ",".join(leaked))
    if run_smoke:
        report = smoke(release, root)
        for check in report.get("checks", []):
            add(f"smoke {check['check']}", check["ok"], check.get("error", ""))
        if not report.get("checks"):
            add("smoke test ran", False, report.get("error", ""))
    return {
        "ok": all(c["ok"] for c in checks),
        "checks": checks,
        "installed": {k: current.get(k) for k in ("tag", "commit", "path", "python_version")},
        "matches_plugin_pin": pinned_match,
    }


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #


def cmd_check(args: argparse.Namespace) -> dict[str, Any]:
    root = install_root()
    pin = load_pin()
    state = load_state(root)
    regs = read_registrations()
    return {
        "command": "check",
        "install_root": str(root),
        "claude_config": str(claude_config_path()),
        "plugin_pin": {
            k: pin.get(k)
            for k in ("version", "tag", "commit", "repository", "subdir", "subdir_tree", "patches")
        },
        "pin_published": pin_is_published(pin),
        "prerequisites": prerequisites(pin),
        "installed": state.get("current"),
        "previous": [p["tag"] for p in state.get("previous", [])],
        "registrations": {
            name: {"present": name in regs, "ours": is_ours(regs.get(name), root),
                   "entry": redact(regs.get(name))}
            for name in SERVER_NAMES
        },
    }


def cmd_plan(args: argparse.Namespace) -> dict[str, Any]:
    root = install_root()
    validate_root(root)
    pin = load_pin()
    prereq = prerequisites(pin)
    checkout = release_dir_for(root, pin)
    release = project_dir(checkout, pin["subdir"])
    source = args.source or pin["repository"]
    tree_step = (
        f"verify {pin['subdir']} tree == {pin.get('subdir_tree')}" if pin["subdir"] else None
    )
    return {
        "command": "plan",
        "ready": prereq["ready"] and pin_is_published(pin),
        "blockers": prereq["missing"]
        + ([] if pin_is_published(pin) else ["The pinned release is not published yet."]),
        "steps": [
            f"git clone --depth 1 --branch {pin['tag']} {source} -> {checkout}",
            f"verify HEAD == {pin['commit']}",
            *([tree_step] if tree_step else []),
            f"verify {pin['subdir'] + '/' if pin['subdir'] else ''}uv.lock SHA-256 == "
            f"{pin['uv_lock_sha256']}",
            f"uv sync --locked --no-dev --python {prereq['python']['path']} (venv in {release / '.venv'})",
            "device-free smoke test (MCP initialize + tools/list, no LLM key, no device)",
            "register artemis + artemis-adb with `claude mcp add-json --scope user`",
            "verify registrations and write state.json",
        ],
        "install_root": str(root),
        "data_dir": str(data_dir(root)),
        "registrations": registration_plan(root, release),
    }


def install_release(
    root: Path, pin: dict[str, Any], source: str, replace_foreign: bool, register: bool
) -> dict[str, Any]:
    validate_root(root)
    prereq = prerequisites(pin)
    if not prereq["ready"]:
        raise SetupError("Missing prerequisites:\n- " + "\n- ".join(prereq["missing"]))
    if not pin_is_published(pin):
        raise SetupError(
            "This plugin version pins an unpublished release (no commit SHA yet). "
            "Nothing was installed."
        )
    checkout = release_dir_for(root, pin)
    release = project_dir(checkout, pin["subdir"])
    if register:
        plan = registration_plan(root, release)
        conflicts = [n for n, p in plan.items() if p["action"] == "conflict"]
        if conflicts and not replace_foreign:
            raise SetupError(
                "Existing MCP registration(s) not created by artemis-setup: "
                + ", ".join(conflicts)
                + ". Nothing was installed. Ask the user; only with explicit approval "
                "re-run with --replace-foreign."
            )
    state = load_state(root)
    marker = checkout / COMPLETE_MARKER
    reused = False
    if marker.is_file() and venv_python(release).is_file():
        reused = True  # idempotent: same tag + commit already installed
    else:
        # A directory without the marker is a previous attempt that did not finish.
        # The venv stores absolute paths, so it is built in its final location.
        if checkout.exists():
            remove_tree(checkout)
        try:
            log_path(root).write_text("", encoding="utf-8")
        except OSError:
            pass
        try:
            progress(root, f"Step 1 of 4: downloading ARTEMIS {pin['tag']} from GitHub.")
            clone_release(pin, source, checkout)
            progress(root, "Step 2 of 4: the release matches the pinned commit, tree and uv.lock.")
            estimate = download_estimate(release / "uv.lock")
            size = (f" {estimate['packages']} packages, about {estimate['mb']} MB to download"
                    f" (about {max(1, round(estimate['mb'] / 60))} min at 1 MB/s)."
                    if estimate else "")
            progress(root, "Step 3 of 4: installing ARTEMIS's Python libraries with uv." + size
                     + " Only the first install downloads them; uv keeps a cache.")
            build_venv(release, prereq["python"]["path"], root)
        except Exception as exc:
            progress(root, f"Stopped: {str(exc).splitlines()[0] if str(exc) else type(exc).__name__}")
            remove_tree(checkout)
            raise
        marker.write_text(json.dumps({"commit": pin["commit"], "at": now()}), encoding="utf-8")
    if reused:
        progress(root, "This release is already installed; nothing to download.")
    progress(root, "Step 4 of 4: starting both ARTEMIS servers without a device (smoke test).")
    report = smoke(release, root)
    if not report.get("ok"):
        progress(root, "Stopped: the smoke test failed; nothing was registered.")
        raise SetupError(
            "Device-free smoke test failed; nothing was registered.\n"
            + json.dumps([c for c in report.get("checks", []) if not c.get("ok")], indent=2)[:3000]
        )
    record = {
        "version": pin["version"],
        "tag": pin["tag"],
        "commit": pin["commit"],
        "uv_lock_sha256": pin["uv_lock_sha256"].upper(),
        "path": str(release),
        "checkout": str(checkout),
        "subdir": pin["subdir"],
        "subdir_tree": pin.get("subdir_tree"),
        "python": prereq["python"]["path"],
        "python_version": prereq["python"]["version"],
        "source": source,
        "installed_at": now(),
    }
    old = state.get("current")
    if old and old["commit"] != record["commit"]:
        state["previous"] = [p for p in state.get("previous", []) if p["commit"] != old["commit"]]
        state["previous"].insert(0, old)
    state["current"] = record
    registrations = {}
    if register:
        registrations = apply_registrations(root, release, state, replace_foreign)
    save_state(root, state)
    log_event(root, state, "install", tag=pin["tag"], commit=pin["commit"], reused=reused,
              registrations=registrations)
    save_state(root, state)
    result = verify(root, pin, run_smoke=False)
    progress(root, "Done." if result.get("ok") else "Finished with failed checks; see the list.")
    return {"installed": record, "reused": reused, "registrations": registrations,
            "smoke": report, "verify": result}


def cmd_install(args: argparse.Namespace) -> dict[str, Any]:
    root = install_root()
    pin = load_pin()
    source = args.source or pin["repository"]
    out = install_release(root, pin, source, args.replace_foreign, not args.no_register)
    out["command"] = "install"
    out["ok"] = out["verify"]["ok"]
    return out


def cmd_register(args: argparse.Namespace) -> dict[str, Any]:
    root = install_root()
    state = load_state(root)
    if not state.get("current"):
        raise SetupError("Nothing is installed yet; run install first.")
    release = Path(state["current"]["path"])
    done = apply_registrations(root, release, state, args.replace_foreign)
    log_event(root, state, "register", registrations=done)
    save_state(root, state)
    return {"command": "register", "registrations": done, "ok": True}


def cmd_verify(args: argparse.Namespace) -> dict[str, Any]:
    root = install_root()
    try:
        pin = load_pin()
    except (OSError, SetupError):
        pin = None
    out = verify(root, pin, run_smoke=not args.no_smoke)
    out["command"] = "verify"
    return out


def cmd_update(args: argparse.Namespace) -> dict[str, Any]:
    root = install_root()
    pin = load_pin()
    state = load_state(root)
    current = state.get("current")
    if current and current["commit"] == pin["commit"]:
        out = verify(root, pin, run_smoke=False)
        return {"command": "update", "ok": out["ok"], "changed": False,
                "message": f"Already on {pin['tag']}.", "verify": out}
    source = args.source or pin["repository"]
    try:
        out = install_release(root, pin, source, args.replace_foreign, True)
    except SetupError:
        raise
    if not out["verify"]["ok"] and current:
        rollback_to(root, load_state(root), current["commit"])
        return {"command": "update", "ok": False, "changed": False, "rolled_back": True,
                "verify": out["verify"]}
    out.update({"command": "update", "ok": out["verify"]["ok"], "changed": True})
    return out


def rollback_to(root: Path, state: dict[str, Any], commit: str | None = None) -> dict[str, Any]:
    previous = state.get("previous") or []
    if not previous:
        raise SetupError("There is no previous release to roll back to.")
    target = next((p for p in previous if commit is None or p["commit"] == commit), None)
    if target is None:
        raise SetupError(f"No previous release with commit {commit}.")
    if not venv_python(Path(target["path"])).is_file():
        raise SetupError(f"The previous release is no longer on disk: {target['path']}")
    current = state.get("current")
    state["previous"] = [p for p in previous if p["commit"] != target["commit"]]
    if current:
        state["previous"].insert(0, current)
    state["current"] = target
    done = apply_registrations(root, Path(target["path"]), state, replace_foreign=False)
    log_event(root, state, "rollback", tag=target["tag"], commit=target["commit"],
              registrations=done)
    save_state(root, state)
    return {"current": target, "registrations": done}


def cmd_rollback(args: argparse.Namespace) -> dict[str, Any]:
    root = install_root()
    state = load_state(root)
    out = rollback_to(root, state)
    out["verify"] = verify(root, None, run_smoke=not args.no_smoke)
    out["command"] = "rollback"
    out["ok"] = out["verify"]["ok"]
    return out


def cmd_uninstall(args: argparse.Namespace) -> dict[str, Any]:
    root = install_root()
    state = load_state(root)
    regs = read_registrations()
    removed, restored, left = [], [], []
    for name in SERVER_NAMES:
        entry = regs.get(name)
        if entry is not None and is_ours(entry, root):
            claude_remove(name)
            removed.append(name)
            backup = state.get("foreign_backup", {}).get(name)
            if backup and args.restore_foreign:
                claude_add(name, backup)
                restored.append(name)
        elif entry is not None:
            left.append(name)
    deleted = []
    if releases_dir(root).exists():
        remove_tree(releases_dir(root))
        deleted.append(str(releases_dir(root)))
    if args.purge_data and data_dir(root).exists():
        remove_tree(data_dir(root))
        deleted.append(str(data_dir(root)))
    state["current"] = None
    state["previous"] = []
    if args.restore_foreign:
        for name in restored:
            state.get("foreign_backup", {}).pop(name, None)
    log_event(root, state, "uninstall", removed=removed, restored=restored)
    save_state(root, state)
    return {
        "command": "uninstall",
        "ok": True,
        "removed_registrations": removed,
        "restored_registrations": restored,
        "left_untouched": left,
        "deleted": deleted,
        "kept": [str(p) for p in (state_path(root), root / "logs")]
        + ([] if args.purge_data else [str(data_dir(root))]),
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def render(result: dict[str, Any]) -> str:
    lines = [f"artemis-setup {result.get('command')}: {'PASS' if result.get('ok') else 'FAIL'}"]
    for check in (result.get("verify") or result).get("checks", []) or []:
        mark = "PASS" if check["ok"] else "FAIL"
        detail = f" — {check['detail']}" if check.get("detail") and not check["ok"] else ""
        lines.append(f"  {mark}  {check['check']}{detail}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="artemis_setup", description=__doc__.split("\n\n")[0])
    parser.add_argument("--json", action="store_true", help="print the full JSON result")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check")
    p = sub.add_parser("prepare")
    p.add_argument("--install", default="",
                   help="comma-separated: python,uv,git,adb (installed with winget)")
    p.add_argument("--add-adb-to-path", action="store_true",
                   help="append the folder of an installed adb to the user PATH")
    p = sub.add_parser("plan")
    p.add_argument("--source", help="override the git source (testing only)")
    for name in ("install", "update"):
        p = sub.add_parser(name)
        p.add_argument("--source", help="override the git source (testing only)")
        p.add_argument("--replace-foreign", action="store_true",
                       help="replace registrations not created by artemis-setup (needs approval)")
        if name == "install":
            p.add_argument("--no-register", action="store_true")
    p = sub.add_parser("register")
    p.add_argument("--replace-foreign", action="store_true")
    p = sub.add_parser("verify")
    p.add_argument("--no-smoke", action="store_true")
    p = sub.add_parser("rollback")
    p.add_argument("--no-smoke", action="store_true")
    p = sub.add_parser("uninstall")
    p.add_argument("--restore-foreign", action="store_true",
                   help="re-register the backed-up registrations this tool replaced")
    p.add_argument("--purge-data", action="store_true", help="also delete the ARTEMIS data dir")
    args = parser.parse_args(argv)

    handlers = {
        "check": cmd_check,
        "prepare": cmd_prepare,
        "plan": cmd_plan,
        "install": cmd_install,
        "register": cmd_register,
        "verify": cmd_verify,
        "update": cmd_update,
        "rollback": cmd_rollback,
        "uninstall": cmd_uninstall,
    }
    try:
        result = handlers[args.command](args)
    except SetupError as exc:
        result = {"command": args.command, "ok": False, "error": str(exc)}
    if args.json or args.command in ("check", "plan", "prepare"):
        print(json.dumps(result, indent=2, default=str))
    else:
        print(render(result))
        if result.get("error"):
            print(f"  ERROR: {result['error']}")
    if args.command in ("check", "plan"):
        return 0
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
