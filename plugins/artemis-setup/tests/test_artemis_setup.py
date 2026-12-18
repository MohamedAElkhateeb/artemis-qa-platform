# Copyright (c) Mohamed A. Elkhateeb
# SPDX-License-Identifier: MIT. See LICENSE in this plugin.

"""Unit tests for scripts/artemis_setup.py (standard library unittest, no network,
no device, no real Claude config). Run: python -m unittest discover -s tests -v"""

import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import artemis_setup as s  # noqa: E402

FAKE_CLAUDE = str(HERE / "fake_claude.py")
SHA = "a" * 40


class _Env(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="artemis-setup-test-"))
        self.root = self.tmp / "home"
        self.cfg = self.tmp / "claude"
        self.cfg.mkdir()
        env = {
            "ARTEMIS_SETUP_HOME": str(self.root),
            "ARTEMIS_SETUP_ALLOW_TEMP": "1",
            "CLAUDE_CONFIG_DIR": str(self.cfg),
            "ARTEMIS_SETUP_CLAUDE": FAKE_CLAUDE,
        }
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write_config(self, servers):
        (self.cfg / ".claude.json").write_text(
            json.dumps({"userID": "x", "mcpServers": servers}), encoding="utf-8"
        )

    def config(self):
        return json.loads((self.cfg / ".claude.json").read_text(encoding="utf-8"))

    def fake_release(self, tag="excp-1.0.0", commit=SHA):
        rel = s.releases_dir(self.root) / f"{tag}-{commit[:12]}"
        py = s.venv_python(rel)
        py.parent.mkdir(parents=True)
        py.write_text("", encoding="utf-8")
        return rel, {
            "version": tag,
            "tag": tag,
            "commit": commit,
            "uv_lock_sha256": "00",
            "path": str(rel),
            "python": "py",
            "python_version": "3.13",
        }


class RootValidation(_Env):
    def test_refuses_program_files_and_claude_dir(self):
        with mock.patch.dict(os.environ, {"ProgramFiles": str(self.tmp / "pf")}):
            with self.assertRaises(s.SetupError):
                s.validate_root(self.tmp / "pf" / "artemis")
        with self.assertRaises(s.SetupError):
            s.validate_root(Path.home() / ".claude" / "plugins" / "x")

    def test_refuses_temp_unless_test_override(self):
        with mock.patch.dict(os.environ, {"ARTEMIS_SETUP_ALLOW_TEMP": "0"}):
            with self.assertRaises(s.SetupError):
                s.validate_root(self.root)
        s.validate_root(self.root)  # allowed with the test override

    def test_refuses_flutter_project(self):
        proj = self.tmp / "app"
        proj.mkdir()
        (proj / "pubspec.yaml").write_text("name: app\n", encoding="utf-8")
        cwd = os.getcwd()
        os.chdir(proj)
        try:
            with self.assertRaises(s.SetupError):
                s.validate_root(proj / "tools" / "artemis")
        finally:
            os.chdir(cwd)

    def test_default_root_is_localappdata(self):
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": str(self.tmp / "lad")}):
            os.environ.pop("ARTEMIS_SETUP_HOME")
            self.assertEqual(s.install_root(), self.tmp / "lad" / "artemis-setup")


class Registrations(_Env):
    def test_expected_registration_is_safe(self):
        rel, _ = self.fake_release()
        wanted = s.expected_registration(self.root, rel)
        self.assertEqual(set(wanted), {"artemis", "artemis-adb"})
        for name, entry in wanted.items():
            self.assertEqual(entry["command"], str(s.venv_python(rel)))
            self.assertEqual(entry["args"], ["-m", s.SERVER_MODULES[name]])
            self.assertEqual(entry["env"]["ARTEMIS_KEEP_DEVICE_AWAKE"], "false")
            self.assertEqual(entry["env"]["ARTEMIS_HELPER_AUTO_INSTALL"], "false")
            self.assertEqual(entry["env"]["ARTEMIS_APP_DIR"], str(s.data_dir(self.root)))
            self.assertEqual(entry["env"]["PYTHONPATH"], str(rel))
            self.assertFalse(any("KEY" in k for k in entry["env"]))

    def test_plan_add_keep_replace_conflict(self):
        rel, _ = self.fake_release()
        old_rel, _ = self.fake_release("excp-0.9.0", "b" * 40)
        wanted = s.expected_registration(self.root, rel)
        own_old = s.expected_registration(self.root, old_rel)["artemis-adb"]
        self.write_config({"artemis-adb": own_old, "unrelated": {"command": "x"}})
        plan = s.registration_plan(self.root, rel)
        self.assertEqual(plan["artemis"]["action"], "add")
        self.assertEqual(plan["artemis-adb"]["action"], "replace-own")
        self.write_config({"artemis": wanted["artemis"], "artemis-adb": {"command": r"C:\Tools\x"}})
        plan = s.registration_plan(self.root, rel)
        self.assertEqual(plan["artemis"]["action"], "keep")
        self.assertEqual(plan["artemis-adb"]["action"], "conflict")

    def test_conflict_needs_explicit_flag_and_is_backed_up(self):
        rel, record = self.fake_release()
        foreign = {"type": "stdio", "command": r"C:\Tools\artemis\.venv\Scripts\python.exe",
                   "args": ["-m", "mcp_server"], "env": {"GEMINI_API_KEY": "secret-value"}}
        self.write_config({"artemis": foreign, "unrelated": {"command": "keep-me"}})
        state = s.load_state(self.root)
        with self.assertRaises(s.SetupError):
            s.apply_registrations(self.root, rel, state, replace_foreign=False)
        self.assertEqual(self.config()["mcpServers"]["artemis"], foreign)  # untouched
        done = s.apply_registrations(self.root, rel, state, replace_foreign=True)
        self.assertEqual(done, {"artemis": "replaced", "artemis-adb": "added"})
        servers = self.config()["mcpServers"]
        self.assertEqual(servers["unrelated"], {"command": "keep-me"})
        self.assertEqual(servers["artemis"], s.expected_registration(self.root, rel)["artemis"])
        self.assertEqual(state["foreign_backup"]["artemis"], foreign)
        # Second run is idempotent.
        self.assertEqual(
            s.apply_registrations(self.root, rel, state, replace_foreign=False),
            {"artemis": "kept", "artemis-adb": "kept"},
        )

    def test_redact_hides_secret_env_values(self):
        entry = {"command": "x", "env": {"GEMINI_API_KEY": "abc", "PATH_X": "ok"},
                 "headers": {"Authorization": "Bearer abc"}}
        red = s.redact(entry)
        self.assertEqual(red["env"]["GEMINI_API_KEY"], "<redacted>")
        self.assertEqual(red["env"]["PATH_X"], "ok")
        self.assertEqual(red["headers"]["Authorization"], "<redacted>")
        self.assertEqual(entry["env"]["GEMINI_API_KEY"], "abc")  # original untouched


class Lifecycle(_Env):
    def test_rollback_and_uninstall_restore(self):
        rel1, rec1 = self.fake_release("excp-1.0.0", "a" * 40)
        rel2, rec2 = self.fake_release("excp-1.1.0", "c" * 40)
        foreign = {"type": "stdio", "command": r"C:\Tools\artemis\.venv\Scripts\python.exe"}
        self.write_config({"artemis": foreign, "other": {"command": "z"}})
        state = s.load_state(self.root)
        state["current"] = rec1
        s.apply_registrations(self.root, rel1, state, replace_foreign=True)
        state["previous"] = [rec1]
        state["current"] = rec2
        s.apply_registrations(self.root, rel2, state, replace_foreign=False)
        s.save_state(self.root, state)

        out = s.rollback_to(self.root, s.load_state(self.root))
        self.assertEqual(out["current"]["commit"], rec1["commit"])
        self.assertEqual(out["registrations"], {"artemis": "updated", "artemis-adb": "updated"})
        st = s.load_state(self.root)
        self.assertEqual(st["previous"][0]["commit"], rec2["commit"])
        self.assertEqual(self.config()["mcpServers"]["artemis"]["command"], str(s.venv_python(rel1)))

        args = mock.Mock(restore_foreign=True, purge_data=False)
        res = s.cmd_uninstall(args)
        self.assertEqual(sorted(res["removed_registrations"]), ["artemis", "artemis-adb"])
        self.assertEqual(res["restored_registrations"], ["artemis"])
        servers = self.config()["mcpServers"]
        self.assertEqual(servers["artemis"], foreign)
        self.assertNotIn("artemis-adb", servers)
        self.assertEqual(servers["other"], {"command": "z"})
        self.assertFalse(s.releases_dir(self.root).exists())

    def test_uninstall_leaves_foreign_registrations(self):
        foreign = {"command": r"C:\elsewhere\python.exe"}
        self.write_config({"artemis": foreign})
        res = s.cmd_uninstall(mock.Mock(restore_foreign=False, purge_data=False))
        self.assertEqual(res["left_untouched"], ["artemis"])
        self.assertEqual(self.config()["mcpServers"]["artemis"], foreign)

    def test_rollback_without_previous_fails(self):
        with self.assertRaises(s.SetupError):
            s.rollback_to(self.root, s.load_state(self.root))


class Pin(_Env):
    def test_shipped_pin_is_well_formed(self):
        pin = s.load_pin()
        self.assertEqual(pin["version"], "custom-1.1.0")
        self.assertEqual(pin["tag"], "artemis-custom-1.1.0")
        self.assertEqual(pin["repository"], "https://github.com/MohamedAElkhateeb/artemis-qa-platform")
        self.assertTrue(s.pin_is_published(pin))
        self.assertEqual(pin["subdir"], "components/artemis")
        self.assertRegex(pin["subdir_tree"], r"^[0-9a-f]{40}$")
        self.assertEqual(pin["provenance"]["commit"], "7549851b51073bb7662e5a0a86a8466cfb88fe69")
        self.assertEqual(pin["patches"], ["ARTEMIS-CUSTOM-0001", "ARTEMIS-CUSTOM-0002", "ARTEMIS-CUSTOM-0003", "ARTEMIS-CUSTOM-0004"])
        self.assertRegex(pin["uv_lock_sha256"], r"^[0-9A-F]{64}$")
        self.assertEqual(
            set(pin["servers"]["artemis-adb"]["required_tools"]) & {"list_devices", "select_device"},
            {"list_devices", "select_device"},
        )

    def test_unpublished_pin_installs_nothing(self):
        pin = dict(s.load_pin(), commit="PENDING-PUBLICATION")
        self.assertFalse(s.pin_is_published(pin))
        with mock.patch.object(s, "prerequisites", return_value={"ready": True, "missing": []}):
            with self.assertRaises(s.SetupError):
                s.install_release(self.root, pin, "src", False, True)
        self.assertFalse(s.releases_dir(self.root).exists())

    def test_missing_prerequisites_install_nothing(self):
        pin = dict(s.load_pin(), commit=SHA)
        prereq = {"ready": False, "missing": ["Git: install Git for Windows"]}
        with mock.patch.object(s, "prerequisites", return_value=prereq):
            with self.assertRaises(s.SetupError) as ctx:
                s.install_release(self.root, pin, "src", False, True)
        self.assertIn("Git", str(ctx.exception))
        self.assertFalse(s.releases_dir(self.root).exists())

    def test_conflict_detected_before_anything_is_installed(self):
        pin = dict(s.load_pin(), commit=SHA)
        self.write_config({"artemis-adb": {"command": r"C:\Tools\artemis\python.exe"}})
        with mock.patch.object(s, "prerequisites", return_value={"ready": True, "missing": []}):
            with self.assertRaises(s.SetupError) as ctx:
                s.install_release(self.root, pin, "src", False, True)
        self.assertIn("artemis-adb", str(ctx.exception))
        self.assertFalse(s.releases_dir(self.root).exists())

    def test_project_dir_and_subdir_validation(self):
        checkout = self.root / "releases" / "x"
        self.assertEqual(s.project_dir(checkout, ""), checkout)
        self.assertEqual(s.project_dir(checkout, "components/artemis"),
                         checkout / "components" / "artemis")
        for bad in ("../outside", "components/../../x"):
            pin_file = self.tmp / "bad-pin.json"
            pin = json.loads(s.DEFAULT_PIN.read_text(encoding="utf-8"))
            pin["subdir"] = bad
            pin_file.write_text(json.dumps(pin), encoding="utf-8")
            with self.assertRaises(s.SetupError):
                s.load_pin(pin_file)

    def test_plan_registers_the_subdir_venv(self):
        pin = s.load_pin()
        with mock.patch.object(s, "prerequisites",
                               return_value={"ready": True, "missing": [],
                                             "python": {"path": "py", "version": "3.13"}}):
            with mock.patch.object(s, "load_pin", return_value=pin):
                out = s.cmd_plan(mock.Mock(source="src"))
        wanted = out["registrations"]["artemis"]["wanted"]
        self.assertIn(str(Path("components") / "artemis" / ".venv"), wanted["command"])
        self.assertTrue(wanted["env"]["PYTHONPATH"].endswith(str(Path("components") / "artemis")))
        self.assertTrue(any("tree ==" in step for step in out["steps"]))


FAKE_WINGET = """
import sys, pathlib, os
# Stands in for winget: "installs" a package by putting its command where winget's
# portable aliases go (%LOCALAPPDATA%\\Microsoft\\WinGet\\Links).
pkg = sys.argv[sys.argv.index("--id") + 1]
name = {"astral-sh.uv": "uv.exe", "Git.Git": "git.exe", "Google.PlatformTools": "adb.exe"}.get(pkg)
log = pathlib.Path(os.environ["FAKE_WINGET_LOG"])
log.write_text(log.read_text() + " ".join(sys.argv[1:]) + "\\n" if log.exists() else " ".join(sys.argv[1:]) + "\\n")
if name:
    links = pathlib.Path(os.environ["LOCALAPPDATA"], "Microsoft", "WinGet", "Links")
    links.mkdir(parents=True, exist_ok=True)
    (links / name).write_text("")
print("Successfully installed")
"""


class Prerequisites(_Env):
    """A Windows machine where tools are installed but not on PATH, or missing."""

    def setUp(self):
        super().setUp()
        self.local = self.tmp / "LocalAppData"
        self.local.mkdir()
        empty = self.tmp / "emptybin"
        empty.mkdir()
        winget = self.tmp / "fake_winget.py"
        winget.write_text(FAKE_WINGET, encoding="utf-8")
        env = {"LOCALAPPDATA": str(self.local), "PATH": str(empty),
               "ARTEMIS_SETUP_WINGET": str(winget), "FAKE_WINGET_LOG": str(self.tmp / "winget.log"),
               "ProgramFiles": str(self.tmp / "ProgramFiles"), "ANDROID_HOME": "", "ANDROID_SDK_ROOT": ""}
        for patcher in (mock.patch.dict(os.environ, env),
                        mock.patch.object(s, "_is_windows", return_value=True),
                        mock.patch.object(s, "find_system_python", return_value=None)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def sdk_adb(self):
        tools = self.local / "Android" / "Sdk" / "platform-tools"
        tools.mkdir(parents=True)
        (tools / "adb.exe").write_text("", encoding="utf-8")
        return tools

    def test_missing_tools_get_winget_fixes(self):
        facts = s.prerequisites(s.load_pin())
        fixes = {(f["tool"], f["do"]): f for f in facts["fixes"]}
        self.assertEqual(set(fixes), {("git", "install"), ("python", "install"), ("uv", "install"),
                                      ("adb", "install")})
        self.assertEqual(fixes[("uv", "install")]["winget"], "astral-sh.uv")
        self.assertEqual(fixes[("python", "install")]["winget"], "Python.Python.3.13")
        self.assertTrue(all(f["automatic"] for f in facts["fixes"]))
        self.assertFalse(facts["ready"])

    def test_android_sdk_adb_is_found_and_offered_for_path(self):
        tools = self.sdk_adb()
        facts = s.prerequisites(s.load_pin())
        self.assertEqual(facts["adb"]["path"], str(tools / "adb.exe"))
        self.assertIn("adb", facts["not_on_path"])
        self.assertIn({"tool": "adb", "do": "add_to_path", "dir": str(tools), "automatic": True},
                      facts["fixes"])

    def test_prepare_installs_only_what_was_named(self):
        tools = self.sdk_adb()
        added = []
        with mock.patch.object(s, "add_to_user_path", side_effect=lambda d: added.append(d) or True):
            out = s.cmd_prepare(argparse.Namespace(install="uv", add_adb_to_path=True))
        log = (self.tmp / "winget.log").read_text()
        self.assertIn("--id astral-sh.uv --exact --source winget", log)
        self.assertNotIn("Git.Git", log)
        self.assertNotIn("Python.Python", log)
        self.assertEqual(added, [str(tools)])
        # uv is usable right away from winget's folder, without a restart.
        uv = out["prerequisites"]["uv"]["path"]
        self.assertEqual(Path(uv), self.local / "Microsoft" / "WinGet" / "Links" / "uv.exe")
        self.assertEqual({f["tool"] for f in out["prerequisites"]["fixes"]}, {"git", "python", "adb"})

    def test_prepare_with_nothing_named_changes_nothing(self):
        with mock.patch.object(s, "add_to_user_path") as add:
            out = s.cmd_prepare(argparse.Namespace(install="", add_adb_to_path=False))
        add.assert_not_called()
        self.assertEqual(out["actions"], [])
        self.assertFalse((self.tmp / "winget.log").exists())

    def test_prepare_rejects_unknown_tools(self):
        with self.assertRaises(s.SetupError):
            s.cmd_prepare(argparse.Namespace(install="uv,chrome", add_adb_to_path=False))


class PathEditing(unittest.TestCase):
    def test_appends_and_keeps_everything_else(self):
        old = "C:\\Windows;%USERPROFILE%\\bin;C:\\Odd Path\\"
        self.assertEqual(s.append_to_path(old, r"C:\sdk\platform-tools"),
                         old + r";C:\sdk\platform-tools")
        self.assertEqual(s.append_to_path(old + ";", "D:\\x"), old + ";D:\\x")
        self.assertEqual(s.append_to_path("", "D:\\x"), "D:\\x")

    def test_does_not_add_twice(self):
        for old in (r"C:\A;c:\sdk\Platform-Tools", "C:\\A;C:\\sdk\\platform-tools\\",
                    r'C:\A;"C:\sdk\platform-tools"'):
            with self.subTest(old=old):
                self.assertIsNone(s.append_to_path(old, r"C:\sdk\platform-tools"))


class Progress(_Env):
    def test_long_command_reports_progress_and_keeps_its_output(self):
        script = self.tmp / "slow.py"
        script.write_text("import time\nprint('Resolved 173 packages')\ntime.sleep(0.7)\n"
                          "print('Installed 173 packages')\n", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            s.run_with_progress([str(script)], cwd=self.tmp, env={}, timeout=60, root=self.root,
                                label="Installing Python libraries", every=0.2)
        log = s.log_path(self.root).read_text(encoding="utf-8")
        self.assertIn("Resolved 173 packages", log)
        self.assertIn("Installed 173 packages", log)
        self.assertIn("Installing Python libraries: still running", log)
        self.assertIn("still running", err.getvalue())

    def test_failure_shows_the_end_of_the_output(self):
        script = self.tmp / "fail.py"
        script.write_text("import sys\nprint('error: no wheel for opencv')\nsys.exit(2)\n",
                          encoding="utf-8")
        with self.assertRaises(s.SetupError) as ctx:
            s.run_with_progress([str(script)], cwd=self.tmp, env={}, timeout=60, root=self.root,
                                label="x", every=5)
        self.assertIn("no wheel for opencv", str(ctx.exception))

    @unittest.skipIf(sys.version_info < (3, 11), "tomllib needs Python 3.11")
    def test_download_estimate_from_the_shipped_lock(self):
        lock = HERE.parents[2] / "components" / "artemis" / "uv.lock"
        if not lock.is_file():
            self.skipTest("not inside the monorepo")
        est = s.download_estimate(lock)
        self.assertGreater(est["packages"], 100)
        self.assertGreater(est["mb"], 100)


class PinMatchesMonorepo(unittest.TestCase):
    """When run inside an artemis-platform checkout that contains the pinned commit, the pin
    must describe that commit exactly (tree of components/artemis and the uv.lock blob hash).
    Skipped elsewhere (for example inside the installed plugin cache)."""

    def test_pin_matches_repository(self):
        import hashlib
        import subprocess
        pin = s.load_pin()
        repo = HERE.parents[2]
        def git(*args, text=True):
            return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=text)
        if git("cat-file", "-e", pin["commit"] + "^{commit}").returncode != 0:
            self.skipTest("not inside a checkout that contains the pinned commit")
        tree = git("rev-parse", f"{pin['commit']}:{pin['subdir']}").stdout.strip()
        self.assertEqual(tree, pin["subdir_tree"])
        blob = git("show", f"{pin['commit']}:{pin['subdir']}/uv.lock", text=False).stdout
        self.assertEqual(hashlib.sha256(blob).hexdigest().upper(), pin["uv_lock_sha256"])
        tagged = git("rev-parse", "--verify", "--quiet", pin["tag"] + "^{commit}").stdout.strip()
        if tagged:
            self.assertEqual(tagged, pin["commit"])


class SkillCommandLines(unittest.TestCase):
    """Every `artemis_setup.py ...` command line a skill tells Claude to run, and every flag in a
    skill's argument-hint, must be accepted by the real argument parser. The command handlers are
    replaced by stubs, so nothing is installed, registered or read."""

    SKILLS = HERE.parent / "skills"
    LINE = re.compile(r'artemis_setup\.py"?[ \t]+([^\n`]*)')
    OPTIONAL = re.compile(r"\[(--[a-z-]+)\]")
    HANDLERS = ["check", "prepare", "plan", "install", "register", "verify", "update", "rollback",
                "uninstall"]

    def setUp(self):
        stub = lambda args: {"command": args.command, "ok": True}  # noqa: E731
        for name in self.HANDLERS:
            p = mock.patch.object(s, f"cmd_{name}", stub)
            p.start()
            self.addCleanup(p.stop)

    def _error(self, argv):
        """None if the parser accepts argv, else argparse's message."""
        err = io.StringIO()
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                s.main(argv)
        except SystemExit as exc:
            return f"{err.getvalue().strip()} (exit {exc.code})"
        return None

    def test_every_documented_command_line_parses(self):
        found = 0
        for skill in sorted(self.SKILLS.glob("*/SKILL.md")):
            text = skill.read_text(encoding="utf-8")
            bases = []
            for args in self.LINE.findall(text):
                base = self.OPTIONAL.sub("", args).split()
                bases.append(base)
                for argv in (base, base + self.OPTIONAL.findall(args)):
                    found += 1
                    with self.subTest(skill=skill.parent.name, argv=argv):
                        self.assertIsNone(self._error(argv))
            hint = re.search(r'^argument-hint:\s*"([^"]*)"', text, re.MULTILINE)
            for flag in self.OPTIONAL.findall(hint.group(1)) if hint else []:
                with self.subTest(skill=skill.parent.name, hint=flag):
                    self.assertTrue(
                        any(self._error(b + [flag]) is None for b in bases),
                        f"no command line of skill '{skill.parent.name}' accepts {flag}",
                    )
        self.assertGreaterEqual(found, 18, "expected the command lines of all six skills")

    def test_json_after_subcommand_is_rejected(self):
        # The regression this class guards: `verify --json` is invalid, `--json verify` is valid.
        self.assertIsNotNone(self._error(["verify", "--json"]))
        self.assertIsNone(self._error(["--json", "verify"]))


if __name__ == "__main__":
    unittest.main()
