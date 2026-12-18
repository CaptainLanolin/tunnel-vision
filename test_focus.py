import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ["FOCUS_DATA_DIR"] = _tmp
os.environ["FOCUS_HOSTS"] = os.path.join(_tmp, "hosts")

import focus_lib as fl  # noqa: E402

ORIGINAL = "# my hosts\r\n127.0.0.1 localhost\r\n10.0.0.5 nas.local\r\n"


class HostsTests(unittest.TestCase):
    def setUp(self):
        Path(fl.HOSTS_PATH).write_text(ORIGINAL, encoding="utf-8", newline="")

    def read(self):
        return Path(fl.HOSTS_PATH).read_bytes().decode()

    def test_apply_and_remove_preserves_original(self):
        self.assertTrue(fl.apply_hosts(["https://www.Facebook.com/home", "reddit.com"], flush=False))
        text = self.read()
        self.assertIn("127.0.0.1 facebook.com", text)
        self.assertIn("127.0.0.1 www.reddit.com", text)
        self.assertTrue(text.startswith(ORIGINAL))
        fl.remove_hosts(flush=False)
        self.assertEqual(self.read(), ORIGINAL)

    def test_idempotent_and_replaces(self):
        fl.apply_hosts(["a.com"], flush=False)
        self.assertFalse(fl.apply_hosts(["a.com"], flush=False))
        fl.apply_hosts(["b.com"], flush=False)
        self.assertNotIn("a.com", self.read())
        self.assertEqual(self.read().count(fl.BEGIN), 1)

    def test_reapplies_after_tampering(self):
        fl.apply_hosts(["a.com"], flush=False)
        Path(fl.HOSTS_PATH).write_text(ORIGINAL, encoding="utf-8", newline="")
        self.assertTrue(fl.apply_hosts(["a.com"], flush=False))
        self.assertIn("a.com", self.read())


class MatcherTests(unittest.TestCase):
    def test_domain_and_app_normalizing(self):
        self.assertEqual(fl.normalize_domain("https://WWW.X.com:443/a?b"), "x.com")
        self.assertEqual(fl.normalize_domain("nonsense"), "")
        self.assertEqual(fl.normalize_app("discord"), "discord.exe")

    def test_chrome_profile_window(self):
        m = fl.window_matches
        self.assertTrue(m("x", "Chrome.UserData.Profile1", ["Profile 1"], []))
        self.assertTrue(m("x", "Chrome._crx_abc.UserData.Profile1", ["Profile 1"], []))  # installed web apps too
        self.assertTrue(m("x", "Chrome", ["Default"], []))
        self.assertFalse(m("x", "Chrome", ["Profile 1"], []))
        self.assertFalse(m("x", "Chrome.UserData.Profile10", ["Profile 1"], []))
        self.assertFalse(m("x", "Brave.UserData.Profile1", ["Profile 1"], []))
        self.assertFalse(m("x", "", ["Profile 1"], []))

    def test_title_terms(self):
        self.assertTrue(fl.window_matches("Slack | general", "X", [], ["slack"]))
        self.assertFalse(fl.window_matches("Slack | general", "X", [], [""]))


class ProcessTests(unittest.TestCase):
    def test_kill_app(self):
        p = subprocess.Popen(["ping", "-n", "30", "127.0.0.1"], stdout=subprocess.DEVNULL)
        time.sleep(0.5)
        self.assertIn("ping.exe", fl.running_processes())
        self.assertIn("ping.exe", fl.kill_apps(["ping"]))
        p.wait(timeout=10)

    def test_path_rules(self):
        self.assertTrue(fl.is_path_rule(r"C:\Apps\tool.exe"))
        self.assertFalse(fl.is_path_rule("Discord.exe"))
        self.assertTrue(fl.path_matches(r"C:\PortableApps\Tool\tool.exe", r"c:\portableapps\tool\tool.exe"))
        self.assertFalse(fl.path_matches(r"C:\Program Files\Tool\tool.exe", r"C:\PortableApps\Tool\tool.exe"))
        self.assertTrue(fl.path_matches(r"C:\Users\a\AppData\Local\Discord\app-1\Discord.exe",
                                        r"C:\Users\*\AppData\Local\Discord\*"))
        self.assertTrue(fl.path_matches(r"C:\x\y.exe", "C:/x/y.exe"))  # forward slashes allowed

    def test_kill_by_path(self):
        p = subprocess.Popen(["ping", "-n", "30", "127.0.0.1"], stdout=subprocess.DEVNULL)
        time.sleep(0.5)
        path = os.path.join(os.environ["SystemRoot"], "System32", "PING.EXE")
        self.assertIn(path.lower(), [k.lower() for k in fl.kill_apps([path])])
        p.wait(timeout=10)


class SessionTests(unittest.TestCase):
    def test_state_roundtrip_and_cleanup(self):
        fl.start_session("T", {"sites": ["a.com"], "apps": ["x"]}, 60, now=1000)
        s = fl.read_state()
        self.assertEqual(s["apps"], ["x.exe"])
        self.assertEqual(s["end_ts"] - s["started_ts"], 60)
        fl.clear_state()
        self.assertIsNone(fl.read_state())

    def test_sub_minute_session_is_active(self):
        s = fl.start_session("T", {"sites": ["a.com"]}, 15)
        self.assertTrue(fl.session_active(s))
        self.assertAlmostEqual(s["end_ts"] - time.time(), 15, delta=1)
        fl.clear_state()

    def test_format_duration(self):
        self.assertEqual(fl.format_duration(15), "15 seconds")
        self.assertEqual(fl.format_duration(60), "1 minute")
        self.assertEqual(fl.format_duration(3000, adjective=True), "50-minute")
        self.assertEqual(fl.format_duration(7200), "2 hours")
        self.assertEqual(fl.format_duration(90), "90 seconds")

    def test_config_defaults_on_corrupt(self):
        fl.CONFIG_PATH.write_text("{bad", encoding="utf-8")
        self.assertIn("Deep Work", fl.load_config()["presets"])

    def test_config_migrates_minutes_to_seconds(self):
        fl.save_config({"presets": {"A": {"sites": ["a.com"]}}, "last_minutes": 25})
        cfg = fl.load_config()
        self.assertEqual(cfg["last_seconds"], 1500)
        self.assertNotIn("last_minutes", cfg)

    def test_colors_are_validated(self):
        self.assertEqual(fl.clean_colors({"a1": "#38BDF8", "a2": "#6366f1"}), {"a1": "#38bdf8", "a2": "#6366f1"})
        self.assertEqual(fl.clean_colors({"a1": "red", "a2": "#12345"}), fl.DEFAULT_COLORS)
        self.assertEqual(fl.clean_colors(None), fl.DEFAULT_COLORS)
        fl.save_config({"presets": {"A": {"sites": ["a.com"]}}, "ui_style": "hud", "colors": {"a1": "#00ff00"}})
        cfg = fl.load_config()
        self.assertNotIn("ui_style", cfg)
        self.assertEqual(cfg["theme"], "hud")
        self.assertTrue(cfg["motion"])
        self.assertEqual(cfg["colors"], {"a1": "#00ff00", "a2": fl.DEFAULT_COLORS["a2"]})
        self.assertEqual(fl.clean_appearance({"theme": "bogus", "motion": 0})["theme"], "space")
        self.assertFalse(fl.clean_appearance({"motion": 0})["motion"])


class NormalizeAppTests(unittest.TestCase):
    def test_bare_names_get_exe(self):
        self.assertEqual(fl.normalize_app("discord"), "discord.exe")
        self.assertEqual(fl.normalize_app("Discord.exe"), "Discord.exe")
        self.assertEqual(fl.normalize_app("tool.com"), "tool.com")  # already has an extension
        self.assertEqual(fl.normalize_app("  "), "")

    def test_path_and_wildcard_rules_unchanged(self):
        self.assertEqual(fl.normalize_app(r"C:\Games\*"), r"C:\Games\*")
        self.assertEqual(fl.normalize_app(r"C:\Games\*\launcher.exe"), r"C:\Games\*\launcher.exe")
        self.assertEqual(fl.normalize_app(r"C:\Apps\tool"), r"C:\Apps\tool")
        self.assertEqual(fl.normalize_app("C:/Apps/*"), "C:/Apps/*")
        self.assertEqual(fl.normalize_app("steam*"), "steam*")


class FrozenPathTests(unittest.TestCase):
    def setUp(self):
        self._saved = {k: getattr(sys, k) for k in ("frozen", "_MEIPASS") if hasattr(sys, k)}
        self._exe = sys.executable

    def tearDown(self):
        for k in ("frozen", "_MEIPASS"):
            if hasattr(sys, k) and k not in self._saved:
                delattr(sys, k)
        for k, v in self._saved.items():
            setattr(sys, k, v)
        sys.executable = self._exe

    def test_frozen_commands(self):
        sys.frozen = True
        sys.executable = r"C:\Program Files\Tunnel Vision\TunnelVision.exe"
        sys._MEIPASS = r"C:\Program Files\Tunnel Vision\_internal"
        self.assertTrue(fl.is_frozen())
        self.assertEqual(fl.enforcer_command(), [sys.executable, "--enforcer"])
        self.assertEqual(fl.gui_command("--minimized"), [sys.executable, "--minimized"])
        self.assertEqual(fl.relaunch_command([sys.executable, "--minimized"]), (sys.executable, "--minimized"))
        self.assertEqual(fl.resource_dir(), Path(sys._MEIPASS))

    def test_source_commands(self):
        if hasattr(sys, "frozen"):
            delattr(sys, "frozen")
        self.assertFalse(fl.is_frozen())
        cmd = fl.enforcer_command()
        self.assertTrue(cmd[0].lower().endswith(("pythonw.exe", "python.exe")))
        self.assertEqual(cmd[1], fl.enforcer_script())
        self.assertEqual(fl.gui_command("--minimized")[1:], [fl.gui_script(), "--minimized"])
        prog, params = fl.relaunch_command([r"C:\src\main.py", "--minimized"])
        self.assertEqual(prog, fl._pythonw())
        self.assertIn("main.py", params)
        self.assertTrue(params.endswith("--minimized"))
        self.assertEqual(fl.resource_dir(), Path(fl.__file__).resolve().parent)

    def test_version(self):
        self.assertEqual(fl.__version__, "1.0.0")


class LogTests(unittest.TestCase):
    def setUp(self):
        for p in (fl.LOG_PATH, fl.LOG_PATH.with_name("enforcer.log.1")):
            if p.exists():
                p.unlink()
        fl._logged.clear()

    def test_rotates_over_limit(self):
        fl.LOG_PATH.write_text("x" * (fl.LOG_MAX_BYTES + 10), encoding="utf-8")
        fl.log("after rotation")
        backup = fl.LOG_PATH.with_name("enforcer.log.1")
        self.assertTrue(backup.exists())
        self.assertGreater(backup.stat().st_size, fl.LOG_MAX_BYTES)
        self.assertLess(fl.LOG_PATH.stat().st_size, 200)
        self.assertIn("after rotation", fl.LOG_PATH.read_text(encoding="utf-8"))

    def test_kill_logged_once(self):
        for _ in range(2):
            p = subprocess.Popen(["ping", "-n", "30", "127.0.0.1"], stdout=subprocess.DEVNULL)
            time.sleep(0.5)
            self.assertIn("ping.exe", fl.kill_apps(["ping.exe"]))
            p.wait(timeout=10)
        text = fl.LOG_PATH.read_text(encoding="utf-8")
        self.assertEqual(text.count("closed ping.exe"), 1)


class SandboxAndUninstallTests(unittest.TestCase):
    def setUp(self):
        Path(fl.HOSTS_PATH).write_text(ORIGINAL, encoding="utf-8", newline="")
        fl.clear_state()

    def test_sandbox_never_touches_tasks(self):
        self.assertTrue(fl.SANDBOX)
        calls = []
        real = subprocess.run
        subprocess.run = lambda *a, **k: calls.append(a)
        try:
            fl._delete_task(fl.TASK_NAME)
            fl._register_logon_task(fl.STARTUP_TASK, ["x.exe"])
            fl.install_resume_task()
            fl.set_startup(True)
            fl.set_startup(False)
        finally:
            subprocess.run = real
        self.assertEqual(calls, [])

    def test_uninstall_check_and_cleanup(self):
        import main
        fl.start_session("T", {"sites": ["a.com"]}, 60)
        fl.apply_hosts(["a.com"], flush=False)
        self.assertEqual(fl.uninstall_check(), 3)
        self.assertEqual(main.main(["--uninstall-check"]), 3)
        self.assertEqual(main.main(["--uninstall-cleanup"]), 3)
        self.assertIn("a.com", Path(fl.HOSTS_PATH).read_text(encoding="utf-8"))  # refused: nothing changed
        fl.clear_state()
        self.assertEqual(main.main(["--uninstall-check"]), 0)
        self.assertEqual(main.main(["--uninstall-cleanup"]), 0)
        self.assertEqual(Path(fl.HOSTS_PATH).read_bytes().decode(), ORIGINAL)


if __name__ == "__main__":
    unittest.main()
