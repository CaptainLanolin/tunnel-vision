"""Core logic for Tunnel Vision - Focus Enhancer: config, hosts file, app killing, Chrome profile windows, session state."""
__version__ = "1.0.1"

import copy
import ctypes
import json
import os
import re
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

DATA_DIR = Path(os.environ.get("FOCUS_DATA_DIR") or Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "TunnelVision")
CONFIG_PATH = DATA_DIR / "config.json"
STATE_PATH = DATA_DIR / "state.json"
LOG_PATH = DATA_DIR / "enforcer.log"
HOSTS_PATH = Path(os.environ.get("FOCUS_HOSTS") or Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "drivers" / "etc" / "hosts")
CHROME_LOCAL_STATE = Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "User Data" / "Local State"
# Sandboxed runs (tests, demo previews) never create, change or delete the real scheduled tasks.
SANDBOX = bool(os.environ.get("FOCUS_DATA_DIR") or os.environ.get("FOCUS_DEMO"))
LOG_MAX_BYTES = 1_000_000

BEGIN = "# TUNNELVISION BEGIN"
END = "# TUNNELVISION END"
TASK_NAME = "TunnelVisionResume"
STARTUP_TASK = "TunnelVisionStartup"
NO_WINDOW = 0x08000000
DETACHED = 0x00000008

SOCIAL_SITES = [
    "facebook.com", "instagram.com", "x.com", "twitter.com", "tiktok.com", "reddit.com",
    "youtube.com", "linkedin.com", "snapchat.com", "netflix.com",
]

DEFAULT_CONFIG = {
    "presets": {
        "Deep Work": {
            "sites": list(SOCIAL_SITES),
            "apps": ["Discord.exe", "Steam.exe"],
            "chrome_profiles": [],
            "window_titles": [],
        },
        "Social Media Only": {
            "sites": list(SOCIAL_SITES),
            "apps": [],
            "chrome_profiles": [],
            "window_titles": [],
        },
    },
    "last_preset": "Deep Work",
    "last_seconds": 3000,
    "start_with_windows": True,
    "theme": "space",
    "colors": {"a1": "#c084fc", "a2": "#f472b6"},
    "motion": True,
}
THEMES = ("space", "aurora", "hud")
DEFAULT_COLORS = {"a1": "#c084fc", "a2": "#f472b6"}


def clean_appearance(settings):
    """Theme, accent colors and background motion, with invalid values replaced by defaults."""
    theme = settings.get("theme", settings.get("ui_style"))
    return {
        "theme": theme if theme in THEMES else "space",
        "colors": clean_colors(settings.get("colors")),
        "motion": bool(settings.get("motion", True)),
    }


def clean_colors(colors):
    """Two accent colors as #rrggbb; anything invalid falls back to the default."""
    colors = colors if isinstance(colors, dict) else {}
    out = {}
    for key, default in DEFAULT_COLORS.items():
        value = str(colors.get(key, "")).strip().lower()
        out[key] = value if re.fullmatch(r"#[0-9a-f]{6}", value) else default
    return out


# ---------- data dir / json ----------

def _write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _rotate_log():
    """Keep enforcer.log under LOG_MAX_BYTES by moving it to enforcer.log.1 (one backup)."""
    try:
        if LOG_PATH.stat().st_size > LOG_MAX_BYTES:
            os.replace(LOG_PATH, LOG_PATH.with_name(LOG_PATH.name + ".1"))
    except OSError:
        pass


def log(msg):
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        _rotate_log()
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass


# ---------- config ----------

def clean_list(items):
    seen, out = set(), []
    for item in items or []:
        item = str(item).strip()
        if item and item.lower() not in seen:
            seen.add(item.lower())
            out.append(item)
    return out


def normalize_domain(text):
    text = (text or "").strip().lower()
    text = re.sub(r"^[a-z][a-z0-9+.-]*://", "", text)
    text = re.split(r"[/?#:]", text, maxsplit=1)[0]
    if text.startswith("www."):
        text = text[4:]
    return text if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", text) else ""


def normalize_app(text):
    """Bare program names get .exe appended ('discord' -> 'discord.exe'). Rules with a wildcard or a path
    separator, and names that already have an extension, are left unchanged."""
    text = (text or "").strip()
    if not text or "*" in text or is_path_rule(text) or os.path.splitext(text)[1]:
        return text
    return text + ".exe"


def clean_preset(p):
    return {
        "sites": clean_list(normalize_domain(s) for s in p.get("sites", [])),
        "apps": clean_list(normalize_app(a) for a in p.get("apps", [])),
        "chrome_profiles": resolve_profile_dirs(p.get("chrome_profiles", [])),
        "window_titles": clean_list(p.get("window_titles", [])),
    }


def load_config():
    cfg = _read_json(CONFIG_PATH)
    if not isinstance(cfg, dict) or not isinstance(cfg.get("presets"), dict) or not cfg["presets"]:
        return copy.deepcopy(DEFAULT_CONFIG)
    cfg["presets"] = {str(k): clean_preset(v) for k, v in cfg["presets"].items() if isinstance(v, dict)}
    if not cfg["presets"]:
        return copy.deepcopy(DEFAULT_CONFIG)
    if cfg.get("last_preset") not in cfg["presets"]:
        cfg["last_preset"] = next(iter(cfg["presets"]))
    try:
        if "last_seconds" in cfg:
            cfg["last_seconds"] = max(1, int(cfg["last_seconds"]))
        else:  # configs saved before durations were stored in seconds
            cfg["last_seconds"] = max(1, int(cfg.get("last_minutes", 50))) * 60
    except (TypeError, ValueError):
        cfg["last_seconds"] = 3000
    cfg.pop("last_minutes", None)
    cfg["start_with_windows"] = bool(cfg.get("start_with_windows", True))
    cfg.update(clean_appearance(cfg))
    cfg.pop("ui_style", None)  # older name for the theme setting
    return cfg


def save_config(cfg):
    _write_json(CONFIG_PATH, cfg)


# ---------- session state ----------

def read_state():
    s = _read_json(STATE_PATH)
    if isinstance(s, dict) and isinstance(s.get("end_ts"), (int, float)):
        return s
    return None


def start_session(preset_name, preset, seconds, now=None):
    now = time.time() if now is None else now
    p = clean_preset(preset)
    state = {"preset": preset_name, "started_ts": now, "end_ts": now + seconds, **p}
    _write_json(STATE_PATH, state)
    return state


def format_duration(seconds, adjective=False):
    """3000 -> '50 minutes' ('50-minute' as an adjective); 15 -> '15 seconds'; 7200 -> '2 hours'."""
    seconds = int(seconds)
    if seconds % 3600 == 0:
        n, unit = seconds // 3600, "hour"
    elif seconds % 60 == 0:
        n, unit = seconds // 60, "minute"
    else:
        n, unit = seconds, "second"
    if adjective:
        return f"{n}-{unit}"
    return f"{n} {unit}{'' if n == 1 else 's'}"


def clear_state():
    try:
        STATE_PATH.unlink()
    except OSError:
        pass


def session_active(state=None):
    state = state or read_state()
    return bool(state) and time.time() < state["end_ts"]


# ---------- hosts file ----------

def _strip_block(text):
    out, skipping = [], False
    for line in text.splitlines(keepends=True):
        s = line.strip()
        if s == BEGIN:
            skipping = True
            continue
        if skipping:
            if s == END:
                skipping = False
            continue
        out.append(line)
    return "".join(out)


def _block_text(domains):
    lines = [BEGIN]
    for d in domains:
        for host in (d, "www." + d):
            lines.append(f"127.0.0.1 {host}")
            lines.append(f"::1 {host}")
    lines.append(END)
    return "\r\n".join(lines) + "\r\n"


def _read_hosts(path):
    try:
        with open(path, "r", encoding="utf-8", errors="surrogateescape", newline="") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def _write_hosts(path, text):
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(text)


def flush_dns():
    if os.environ.get("FOCUS_HOSTS"):  # sandboxed hosts file: the system DNS cache is not ours to flush
        return
    try:
        subprocess.run(["ipconfig", "/flushdns"], capture_output=True, creationflags=NO_WINDOW, timeout=15)
    except (OSError, subprocess.SubprocessError):
        pass


def apply_hosts(domains, path=None, flush=True):
    """Ensure the hosts file has exactly our block for `domains`. Returns True if the file changed."""
    path = path or HOSTS_PATH
    domains = clean_list(normalize_domain(d) for d in domains)
    current = _read_hosts(path)
    base = _strip_block(current)
    if base and not base.endswith("\n"):
        base += "\r\n"
    new = base + (_block_text(domains) if domains else "")
    if new == current:
        return False
    _write_hosts(path, new)
    if flush:
        flush_dns()
    return True


def remove_hosts(path=None, flush=True):
    return apply_hosts([], path=path, flush=flush)


# ---------- processes ----------

def running_processes():
    """Lower-cased image names of running processes."""
    r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                       creationflags=NO_WINDOW, timeout=30)
    names = set()
    for line in r.stdout.splitlines():
        m = re.match(r'"([^"]+)"', line)
        if m:
            names.add(m.group(1).lower())
    return names


def is_path_rule(app):
    return "\\" in app or "/" in app


def path_matches(path, pattern):
    """Case-insensitive match of a full exe path against a rule. `*` is a wildcard."""
    rx = ".*".join(re.escape(part) for part in pattern.replace("/", "\\").lower().split("*"))
    return re.fullmatch(rx, (path or "").lower()) is not None


def process_paths():
    """(pid, full exe path) for every running process we are allowed to query."""
    k32 = ctypes.WinDLL("kernel32")
    psapi = ctypes.WinDLL("psapi")
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                               ctypes.POINTER(wintypes.DWORD)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    pids = (wintypes.DWORD * 16384)()
    used = wintypes.DWORD()
    if not psapi.EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(used)):
        return []
    out = []
    for pid in pids[:used.value // ctypes.sizeof(wintypes.DWORD)]:
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            continue
        try:
            buf = ctypes.create_unicode_buffer(32768)
            size = wintypes.DWORD(32768)
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                out.append((pid, buf.value))
        finally:
            k32.CloseHandle(h)
    return out


_logged = set()


def _log_once(msg):
    if msg not in _logged and len(_logged) < 200:
        _logged.add(msg)
        log(msg)


def kill_apps(apps):
    """Kill processes matching `apps`: plain entries match the image name, entries containing a
    backslash match the full exe path (* wildcard allowed). Returns list of names/paths killed."""
    rules = [normalize_app(a) for a in apps if a.strip()]
    wanted = {a.lower(): a for a in rules if not is_path_rule(a)}
    patterns = [a for a in rules if is_path_rule(a)]
    killed = []
    if wanted:
        for name in running_processes() & set(wanted):
            r = subprocess.run(["taskkill", "/F", "/T", "/IM", wanted[name]], capture_output=True,
                               creationflags=NO_WINDOW, timeout=30)
            _log_once(f"closed {name} (taskkill exit code {r.returncode})")
            killed.append(name)
    if patterns:
        for pid, path in process_paths():
            if any(path_matches(path, p) for p in patterns):
                # no /T: only kill processes whose own path matches
                r = subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True,
                                   creationflags=NO_WINDOW, timeout=30)
                _log_once(f"closed {path} (taskkill exit code {r.returncode})")
                killed.append(path)
    return killed


# ---------- windows (Chrome profiles / title matching) ----------

def chrome_profiles():
    """(directory, display name) for each Chrome profile on this machine, e.g. ('Profile 1', 'Personal')."""
    data = _read_json(CHROME_LOCAL_STATE) or {}
    cache = (data.get("profile") or {}).get("info_cache") or {}
    pairs = [(k, v.get("name", k)) for k, v in cache.items() if isinstance(v, dict)]
    return sorted(pairs, key=lambda p: p[1].lower())


def resolve_profile_dirs(values):
    """Accept profile directories or display names; return profile directories."""
    lookup = {}
    for d, name in chrome_profiles():
        lookup[d.lower()] = d
        lookup.setdefault(name.lower(), d)
    return clean_list(lookup.get(str(v).strip().lower(), str(v).strip()) for v in values or [])


_AUMID_RE = re.compile(r"^Chrome(\._crx_[^.]+)?(\.UserData\.(?P<dir>.+))?$")


def aumid_profile_dir(aumid):
    """Chrome tags each window with a per-profile AppUserModelID (e.g. 'Chrome.UserData.Profile1').
    Returns the profile directory with spaces removed and lower-cased, or None if not a Chrome window."""
    m = _AUMID_RE.match(aumid or "")
    if not m:
        return None
    return (m.group("dir") or "Default").replace(" ", "").lower()


def window_matches(title, aumid, profile_dirs, title_terms):
    """Pure matcher: should this window be closed?"""
    wanted = {d.replace(" ", "").lower() for d in profile_dirs if d.strip()}
    if wanted and aumid_profile_dir(aumid) in wanted:
        return True
    low = title.lower()
    return any(t.lower() in low for t in title_terms if t.strip())


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort), ("Data3", ctypes.c_ushort),
                ("Data4", ctypes.c_ubyte * 8)]

    @classmethod
    def parse(cls, text):
        import uuid
        u = uuid.UUID(text)
        return cls(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))


class _PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", _GUID), ("pid", ctypes.c_ulong)]


class _PROPVARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                ("ptr", ctypes.c_void_p), ("extra", ctypes.c_void_p)]


def window_aumid(hwnd):
    """The window's System.AppUserModel.ID property, or '' if it has none."""
    iid = _GUID.parse("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")  # IPropertyStore
    store = ctypes.c_void_p()
    shell32 = ctypes.windll.shell32
    shell32.SHGetPropertyStoreForWindow.argtypes = [wintypes.HWND, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)]
    if shell32.SHGetPropertyStoreForWindow(hwnd, ctypes.byref(iid), ctypes.byref(store)) != 0 or not store:
        return ""
    vtbl = ctypes.cast(ctypes.cast(store, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    get_value = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(_PROPERTYKEY),
                                   ctypes.POINTER(_PROPVARIANT))(vtbl[5])
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
    key = _PROPERTYKEY(_GUID.parse("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), 5)
    var = _PROPVARIANT()
    result = ""
    try:
        # S_FALSE (1) still returns a value here, so accept any non-failing HRESULT
        if get_value(store, ctypes.byref(key), ctypes.byref(var)) >= 0 and var.vt == 31 and var.ptr:  # VT_LPWSTR
            result = ctypes.wstring_at(var.ptr)
    finally:
        ctypes.windll.ole32.PropVariantClear(ctypes.byref(var))
        release(store)
    return result


def _enum_windows():
    user32 = ctypes.windll.user32
    out = []
    proc_t = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                title = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, title, n + 1)
                cls = ctypes.create_unicode_buffer(256)
                user32.GetClassNameW(hwnd, cls, 256)
                out.append((hwnd, title.value, cls.value))
        return True

    user32.EnumWindows(proc_t(cb), 0)
    return out


def close_windows(profile_dirs, title_terms):
    """Politely close (WM_CLOSE) every matching window. Returns number closed."""
    if not profile_dirs and not title_terms:
        return 0
    user32 = ctypes.windll.user32
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    count = 0
    for hwnd, title, cls in _enum_windows():
        aumid = window_aumid(hwnd) if profile_dirs and cls == "Chrome_WidgetWin_1" else ""
        if window_matches(title, aumid, profile_dirs, title_terms):
            user32.PostMessageW(hwnd, 0x0010, 0, 0)
            count += 1
    return count


# ---------- enforcement ----------

def enforce_once(state, hosts_path=None):
    apply_hosts(state.get("sites", []), path=hosts_path)
    kill_apps(state.get("apps", []))
    close_windows(state.get("chrome_profiles", []), state.get("window_titles", []))


def finish_session(hosts_path=None):
    remove_hosts(path=hosts_path)
    _delete_task(TASK_NAME)
    clear_state()


# ---------- launching the enforcer ----------

def is_frozen():
    """True when running as the packaged TunnelVision.exe (PyInstaller)."""
    return bool(getattr(sys, "frozen", False))


def resource_dir():
    """Folder holding ui/ and assets/: the PyInstaller bundle when frozen, the source folder otherwise."""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


def _pythonw():
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    return str(pyw if pyw.exists() else exe)


def enforcer_script():
    return str(Path(__file__).with_name("focus_enforcer.py"))


def gui_script():
    return str(Path(__file__).with_name("focus_gui.py"))


def enforcer_command():
    if is_frozen():
        return [sys.executable, "--enforcer"]
    return [_pythonw(), enforcer_script()]


def gui_command(*args):
    if is_frozen():
        return [sys.executable, *args]
    return [_pythonw(), gui_script(), *args]


def relaunch_command(argv=None):
    """(program, parameters) to relaunch this process elevated with the same arguments."""
    argv = list(sys.argv if argv is None else argv)
    if is_frozen():
        return sys.executable, subprocess.list2cmdline(argv[1:])
    script = str(Path(argv[0]).resolve()) if argv else gui_script()
    return _pythonw(), subprocess.list2cmdline([script, *argv[1:]])


def spawn_enforcer():
    subprocess.Popen(enforcer_command(), creationflags=DETACHED | NO_WINDOW | 0x00000200,
                     close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _ps_quote(text):
    return "'" + text.replace("'", "''") + "'"


def _register_logon_task(name, command):
    """Create an elevated run-at-logon task for the current user that runs `command` (a list).
    PowerShell is used instead of schtasks.exe because schtasks tasks refuse to start on battery power
    and are killed after 72 hours, which would break laptops and long sessions."""
    if SANDBOX:
        return
    program, args = command[0], subprocess.list2cmdline(command[1:])
    ps = (
        f"$a = New-ScheduledTaskAction -Execute {_ps_quote(program)}"
        + (f" -Argument {_ps_quote(args)}" if args else "") + "; "
        "$t = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME; "
        "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries "
        "-ExecutionTimeLimit ([TimeSpan]::Zero); "
        "$p = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Highest; "
        f"Register-ScheduledTask -TaskName {_ps_quote(name)} -Action $a -Trigger $t -Settings $s -Principal $p -Force | Out-Null"
    )
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True,
                   creationflags=NO_WINDOW, timeout=60)


def _delete_task(name):
    if SANDBOX:
        return
    subprocess.run(["schtasks", "/Delete", "/TN", name, "/F"], capture_output=True, creationflags=NO_WINDOW)


def install_resume_task():
    """Resume enforcement at logon if the machine is rebooted mid-session."""
    _register_logon_task(TASK_NAME, enforcer_command())


def set_startup(enabled):
    """Start the app (minimized) when you log in to Windows. Safe to call repeatedly; it refreshes the path."""
    if enabled:
        _register_logon_task(STARTUP_TASK, gui_command("--minimized"))
    else:
        _delete_task(STARTUP_TASK)


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False


# ---------- enforcer loop and uninstall helpers ----------

ENFORCER_MUTEX = "Global\\TunnelVisionEnforcer"
EXIT_SESSION_ACTIVE = 3


def run_enforcer():
    """Re-apply the session's blocks every 1.5 s until it ends, then clean up. One enforcer at a time."""
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    handle = kernel32.CreateMutexW(None, False, ENFORCER_MUTEX)
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS: another enforcer is running
        return 0
    log("enforcer started")
    try:
        while True:
            state = read_state()
            if not state or time.time() >= state["end_ts"]:
                finish_session()
                log("session finished, cleaned up")
                return 0
            try:
                enforce_once(state)
            except Exception as e:  # keep enforcing no matter what
                log(f"enforce error: {e!r}")
            time.sleep(1.5)
    finally:
        kernel32.CloseHandle(handle)


def enforcer_running():
    """True while some enforcer holds its mutex."""
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenMutexW.restype = wintypes.HANDLE
    h = kernel32.OpenMutexW(0x00100000, False, ENFORCER_MUTEX)  # SYNCHRONIZE
    if h:
        kernel32.CloseHandle(h)
        return True
    return kernel32.GetLastError() == 5  # exists, but we may not open it


def uninstall_check():
    """Exit code for the installer: 3 while a session is active, 0 otherwise."""
    return EXIT_SESSION_ACTIVE if session_active() else 0


def uninstall_cleanup(wait_seconds=6.0):
    """Undo everything the app set up, unless a session is active (then exit 3 and change nothing).
    Any enforcer still running sees no active session and exits on its own; wait for that."""
    if session_active():
        return EXIT_SESSION_ACTIVE
    deadline = time.time() + wait_seconds
    while enforcer_running() and time.time() < deadline:
        time.sleep(0.25)
    remove_hosts()
    clear_state()
    _delete_task(TASK_NAME)
    _delete_task(STARTUP_TASK)
    log("uninstall cleanup done")
    return 0
