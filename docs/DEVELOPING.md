# Developing Tunnel Vision

## Layout

| Path | What it is |
|---|---|
| `main.py` | Single entry point. No flags opens the window; `--minimized`, `--enforcer`, `--uninstall-check`, `--uninstall-cleanup` |
| `focus_lib.py` | All logic: config, hosts file, closing programs, Chrome profile windows, session state, scheduled tasks, enforcer loop |
| `focus_gui.py` | The window. A thin pywebview bridge between `ui/` and `focus_lib` |
| `focus_enforcer.py` | Runs the enforcer loop from source |
| `ui/` | The interface: `index.html`, `styles.css`, `app.js` |
| `assets/` | Icons, drawn by `tools/make_icon.py` |
| `TunnelVision.spec`, `version_info.txt`, `build.ps1` | PyInstaller build |
| `installer/` | Inno Setup script and the system-changes page |
| `tests/` | Unit tests live in `test_focus.py`; `tests/*.ps1` exercise the built exe and the installer |

## Run from source

Needs Windows 10 or 11 and Python 3.13 or 3.14.

```powershell
python -m pip install -r requirements.txt
python main.py
```

The window asks for administrator rights (UAC) because it edits the hosts file.

### Safe preview

Nothing on the system is touched when these variables are set:

```powershell
$env:FOCUS_DEMO = "1"
$env:FOCUS_DATA_DIR = "$env:TEMP\tv-demo"
$env:FOCUS_HOSTS = "$env:TEMP\tv-demo\hosts"
python main.py
```

Demo mode starts no enforcer and does not elevate. Whenever `FOCUS_DATA_DIR` or `FOCUS_DEMO` is set, scheduled tasks are never created or deleted.

You can also open `ui/index.html` in any browser. With no Python bridge it runs on built-in sample data. A URL hash such as `#shot=active&theme=space&a1=c084fc&a2=f472b6` puts it in screenshot mode (`shot` is `idle`, `active`, `presets`, `profiles`, `settings` or `confirm`); `tools/screenshots.ps1` uses this to render the images in `docs/assets/`.

## How the UI talks to Python

The interface is a web page shown in a frameless native window by [pywebview](https://pywebview.flowrl.com), which uses the Edge WebView2 runtime built into Windows. Every public method of `focus_gui.Api` is callable from JavaScript as `window.pywebview.api.<name>()`. The page is loaded from disk; there is no web server.

## How the lock works

Starting a session writes `state.json` to `C:\ProgramData\TunnelVision` and launches the enforcer, a background process independent of the window. It re-applies the blocks every 1.5 seconds, so removed hosts entries come back and closed programs stay closed. A scheduled task (`TunnelVisionResume`) restarts it at sign-in if the PC restarts mid-session. At the end time it removes the hosts block, the task and the state file, then exits.

A second task (`TunnelVisionStartup`) opens the app minimized at sign-in when "Start with Windows" is on. Both tasks run elevated without a UAC prompt and may start on battery power. They are created with PowerShell's ScheduledTasks module because `schtasks.exe` tasks do not start on battery and stop after 72 hours.

Chrome profile blocking identifies each window by the per-profile taskbar ID Chrome assigns it (for example `Chrome.UserData.Profile1`; plain `Chrome` is the Default profile). Windows of installed Chrome apps in a blocked profile are closed too. Only Google Chrome is matched, not Brave or Edge.

Program rules are either a process name (`Discord.exe`; `.exe` is added to a bare name) or a full path with `*` wildcards (`C:\Games\*\launcher.exe`), which matches the running program's own path, so one copy of a program can be blocked while another is left alone.

## Tests

```powershell
python -B -m unittest test_focus -v
```

The tests point `FOCUS_DATA_DIR` and `FOCUS_HOSTS` at a temp folder. Process tests start their own `ping.exe` and close it.

After building:

```powershell
powershell -ExecutionPolicy Bypass -File tests\exe_t1_enforcer.ps1 -Exe dist\TunnelVision\TunnelVision.exe
powershell -ExecutionPolicy Bypass -File tests\exe_t2_gui_demo.ps1 -Exe dist\TunnelVision\TunnelVision.exe -Out $env:TEMP\t2.png -SecondLaunch
powershell -ExecutionPolicy Bypass -File tests\installer_tests.ps1 -Setup dist\TunnelVision-Setup-1.0.0.exe
```

## Build

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" installer\installer.iss
```

`build.ps1` creates `.venv-build`, installs the pinned dependencies and PyInstaller 6.21.0, runs the unit tests and builds `dist\TunnelVision\TunnelVision.exe`. Inno Setup then writes `dist\TunnelVision-Setup-<version>.exe`. CI does the same on every push (`.github/workflows/build.yml`) and publishes a release for every `v*` tag.

The exe uses an `asInvoker` manifest and elevates itself, so tests and demo previews can run without UAC.

## Releasing

1. Update `__version__` in `focus_lib.py`, the four version numbers in `version_info.txt`, and the default in `installer/installer.iss`.
2. Commit, then tag: `git tag vX.Y.Z` and `git push origin vX.Y.Z`.
3. CI checks that the tag matches `__version__`, builds, and attaches the installer, a stable-named copy and `SHA256SUMS.txt` to the release.
