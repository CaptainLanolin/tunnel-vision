"""Tunnel Vision - Focus Enhancer window. The interface is HTML/CSS/JS in ui/, shown in a frameless native
window by pywebview (Edge WebView2 on Windows). This module is the bridge between that UI and focus_lib.

Set FOCUS_DEMO=1 (with FOCUS_DATA_DIR pointing at a temp folder) to preview the real window with no side
effects: no enforcer, no hosts edits, no scheduled tasks."""
import ctypes
import os
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

import webview

import focus_lib as fl

APP_NAME = "Tunnel Vision - Focus Enhancer"
RES = fl.resource_dir()
UI_INDEX = RES / "ui" / "index.html"
ICON = RES / "assets" / "icon.ico"
DEMO = bool(os.environ.get("FOCUS_DEMO"))
SANDBOX = fl.SANDBOX  # never touch real scheduled tasks when sandboxed
GUI_MUTEX = "Local\\TunnelVisionGUI"


def relaunch_as_admin():
    program, params = fl.relaunch_command()
    ctypes.windll.shell32.ShellExecuteW(None, "runas", program, params, str(Path(program).parent), 1)


def acquire_single_instance():
    """Own the GUI mutex. Returns its handle, or None if another window already owns it."""
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    handle = kernel32.CreateMutexW(None, False, GUI_MUTEX)
    err = kernel32.GetLastError()
    if not handle or err == 183:  # ERROR_ALREADY_EXISTS (or access denied: owned by an elevated copy)
        if handle:
            kernel32.CloseHandle(handle)
        return None
    return handle


def focus_existing_window():
    user32 = ctypes.windll.user32
    user32.FindWindowW.restype = wintypes.HWND
    hwnd = user32.FindWindowW(None, APP_NAME)
    if hwnd:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
    return bool(hwnd)


class Api:
    """Every public method is callable from JavaScript as window.pywebview.api.<name>()."""

    def __init__(self):
        self._window = None
        self._lock = threading.Lock()
        self._maximized = False

    # ----- reads -----
    def bootstrap(self):
        return {
            "config": fl.load_config(),
            "profiles": [{"dir": d, "name": n} for d, n in fl.chrome_profiles()],
            "session": self.session(),
            "demo": DEMO,
            "version": fl.__version__,
        }

    def session(self):
        s = fl.read_state()
        if not fl.session_active(s):
            if s:
                if DEMO:
                    fl.clear_state()
                else:
                    fl.spawn_enforcer()  # ended while the enforcer wasn't running; it cleans up and exits
            return None
        return {k: s.get(k) for k in ("preset", "started_ts", "end_ts", "sites", "apps", "chrome_profiles",
                                      "window_titles")}

    def running_processes(self):
        return sorted(fl.running_processes())

    # ----- presets -----
    def save_preset(self, old_name, new_name, preset):
        new_name = (new_name or "").strip()
        with self._lock:
            if fl.session_active():
                return {"ok": False, "error": "Presets are locked while a focus session is running."}
            cfg = fl.load_config()
            if not new_name:
                return {"ok": False, "error": "Give the preset a name."}
            if new_name != old_name and new_name in cfg["presets"]:
                return {"ok": False, "error": "A preset with that name already exists."}
            cleaned = fl.clean_preset(preset)
            presets = {}
            for n, p in cfg["presets"].items():  # preserve order, support rename
                if n == old_name:
                    presets[new_name] = cleaned
                elif n != new_name:
                    presets[n] = p
            presets.setdefault(new_name, cleaned)
            cfg["presets"] = presets
            if cfg["last_preset"] == old_name:
                cfg["last_preset"] = new_name
            fl.save_config(cfg)
            return {"ok": True, "name": new_name, "config": cfg}

    def new_preset(self):
        with self._lock:
            cfg = fl.load_config()
            n, i = "New preset", 2
            while n in cfg["presets"]:
                n, i = f"New preset {i}", i + 1
            cfg["presets"][n] = {"sites": [], "apps": [], "chrome_profiles": [], "window_titles": []}
            fl.save_config(cfg)
            return {"name": n, "config": cfg}

    def delete_preset(self, name):
        with self._lock:
            cfg = fl.load_config()
            if len(cfg["presets"]) > 1 and not fl.session_active():
                cfg["presets"].pop(name, None)
                if cfg["last_preset"] not in cfg["presets"]:
                    cfg["last_preset"] = next(iter(cfg["presets"]))
                fl.save_config(cfg)
            return {"config": cfg}

    # ----- settings -----
    def set_startup(self, enabled):
        with self._lock:
            cfg = fl.load_config()
            cfg["start_with_windows"] = bool(enabled)
            fl.save_config(cfg)
        apply_startup(bool(enabled))

    def set_appearance(self, settings):
        """settings: any of theme, colors, motion. Returns the cleaned, saved values."""
        with self._lock:
            cfg = fl.load_config()
            cfg.update(fl.clean_appearance({**cfg, **(settings or {})}))
            fl.save_config(cfg)
            return {k: cfg[k] for k in ("theme", "colors", "motion")}

    # ----- session -----
    def start(self, name, seconds):
        with self._lock:
            if fl.session_active():
                return {"ok": False, "error": "A focus session is already running."}
            cfg = fl.load_config()
            preset = cfg["presets"].get(name)
            try:
                seconds = int(seconds)
            except (TypeError, ValueError):
                seconds = 0
            if not preset or seconds < 1:
                return {"ok": False, "error": "Pick a preset and a duration."}
            cfg["last_preset"], cfg["last_seconds"] = name, seconds
            fl.save_config(cfg)
            state = fl.start_session(name, preset, seconds)
            if DEMO:
                return {"ok": True}
            try:
                fl.apply_hosts(state["sites"])
                fl.install_resume_task()
                fl.spawn_enforcer()
            except OSError as e:
                fl.clear_state()
                return {"ok": False, "error": f"Blocking could not start: {e}"}
            return {"ok": True}

    # ----- window controls (frameless window) -----
    def minimize(self):
        self._window.minimize()

    def toggle_maximize(self):
        if self._maximized:
            self._window.restore()
        else:
            self._window.maximize()
        self._maximized = not self._maximized

    def close(self):
        self._window.destroy()


def apply_startup(enabled):
    """Create or remove the run-at-logon task in the background (it shells out to PowerShell)."""
    if not SANDBOX:
        threading.Thread(target=fl.set_startup, args=(enabled,), daemon=True).start()


def polish_window(window):
    """Window icon plus Windows 11 rounded corners for the frameless window."""
    try:
        hwnd = window.native.Handle.ToInt64()
    except Exception:
        return
    user32, dwm = ctypes.windll.user32, ctypes.windll.dwmapi
    user32.LoadImageW.restype = wintypes.HANDLE
    user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                  wintypes.UINT]
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    if ICON.exists():
        for which, size in ((1, 32), (0, 16)):  # ICON_BIG, ICON_SMALL
            h = user32.LoadImageW(None, str(ICON), 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
            if h:
                user32.SendMessageW(hwnd, 0x80, which, h)  # WM_SETICON
    try:
        dwm.DwmSetWindowAttribute(wintypes.HWND(hwnd), 33, ctypes.byref(ctypes.c_int(2)), 4)  # round corners
    except OSError:
        pass


def main(minimized=False):
    api = Api()
    window = webview.create_window(
        APP_NAME, url=str(UI_INDEX), js_api=api, width=1100, height=780, min_size=(940, 680),
        frameless=True, easy_drag=False, background_color="#060814", minimized=minimized,
    )
    api._window = window
    window.events.shown += lambda: polish_window(window)
    if fl.session_active(fl.read_state()) and not DEMO:
        fl.spawn_enforcer()  # no-op if one is already running
    apply_startup(fl.load_config()["start_with_windows"])  # also refreshes the task path if the app was moved
    webview.start(private_mode=True, icon=str(ICON) if ICON.exists() else None)


def run(minimized=False):
    """Single instance, elevation, then the window. Returns a process exit code."""
    handle = acquire_single_instance()
    if handle is None:
        focus_existing_window()
        return 0
    if not fl.is_admin() and not DEMO:
        ctypes.windll.kernel32.CloseHandle(handle)  # let the elevated copy take the mutex
        relaunch_as_admin()
        return 0
    main(minimized=minimized)
    return 0


if __name__ == "__main__":
    sys.exit(run(minimized="--minimized" in sys.argv))
