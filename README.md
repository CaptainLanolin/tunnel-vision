# Tunnel Vision

Locked focus sessions for Windows. Pick a preset and a duration, and the websites, programs and Chrome profiles in it stay blocked until the timer ends. There is no stop button.

**Windows 10 and 11 only.** Free and open source under the [MIT License](LICENSE).

**[Download the installer](https://github.com/CaptainLanolin/tunnel-vision/releases/latest/download/TunnelVision-Setup.exe)** · [Website](https://captainlanolin.github.io/tunnel-vision/) · [Releases](https://github.com/CaptainLanolin/tunnel-vision/releases)

![Tunnel Vision, Focus tab in the Deep Space theme](docs/assets/idle-space.png)

## What it does

- **Websites:** blocked through the Windows hosts file, including the `www.` version and IPv6.
- **Programs:** closed whenever they start. Use a process name (`Discord.exe`) or a full path with `*` wildcards (`C:\Games\*\launcher.exe`) to block one copy of a program and leave another alone. "Pick from running programs" lists what is open.
- **Chrome profiles:** block some profiles and keep others. A blocked profile's windows close as soon as they open.
- **Window titles:** any window whose title contains your text is closed.
- **Locked sessions:** no stop button, and closing the window or restarting the PC does not end a session.
- **Presets:** save as many block lists as you like.
- **Durations:** 25, 50 or 90 minutes, 2 hours, or a custom length. Quick test sessions of 10, 15 or 30 seconds let you try a preset out.
- **Escalating confirmations:** sessions under 50 minutes ask once, from 50 minutes twice, and from 2 hours three times. Each extra confirmation keeps its button disabled for 2 seconds so a double click can't skip it.
- **Themes:** Deep Space, Aurora Glass or Neon HUD, with ten color schemes or your own two colors.

| Session running | Presets | Chrome profiles |
|---|---|---|
| ![Active session](docs/assets/active.png) | ![Preset editor](docs/assets/presets.png) | ![Chrome profiles](docs/assets/profiles.png) |

## Install

1. Download [TunnelVision-Setup.exe](https://github.com/CaptainLanolin/tunnel-vision/releases/latest/download/TunnelVision-Setup.exe) from the latest release.
2. Run it. Releases are **not code-signed yet** (see [Code signing policy](#code-signing-policy)), so Windows SmartScreen may show "Windows protected your PC". Click **More info**, then **Run anyway**. SmartScreen warns about any new program that has no signature and few downloads; it does not mean a virus was found. You can check the file against `SHA256SUMS.txt` on the release page:
   ```powershell
   Get-FileHash .\TunnelVision-Setup.exe -Algorithm SHA256
   ```
3. Approve the administrator prompt. The installer shows exactly what the app changes before it installs anything.

Tunnel Vision needs administrator rights to edit the hosts file, so Windows asks for permission (UAC) each time you open it.

## What it changes on your PC

During a focus session, and only for what is in your preset:

| Change | Details | Undone |
|---|---|---|
| Hosts file | Lines between `# TUNNELVISION BEGIN` and `# TUNNELVISION END` in `C:\Windows\System32\drivers\etc\hosts`. Nothing else in the file is touched. | When the session ends, and on uninstall |
| Programs and windows | Closes the programs, Chrome profiles and window titles in your preset whenever they appear. | Nothing to undo; they can open again after the session |
| Scheduled task `TunnelVisionResume` | Restarts blocking at sign-in if the PC restarts mid-session. | When the session ends, and on uninstall |
| Scheduled task `TunnelVisionStartup` | Opens Tunnel Vision minimized at sign-in ("Start with Windows", on by default, switch it off in Settings). | When you switch it off, and on uninstall |
| Settings | Presets and settings in `C:\ProgramData\TunnelVision`. | The uninstaller offers to delete them |

## Locked sessions and the emergency exit

A session cannot be stopped from the app. That is the point: it is a commitment device. It is not security software, and an administrator can always end it. If you are truly stuck, open PowerShell **as administrator** and run:

```powershell
Stop-Process -Name TunnelVision -Force
Remove-Item C:\ProgramData\TunnelVision\state.json
schtasks /Delete /TN TunnelVisionResume /F
& "C:\Program Files\Tunnel Vision\TunnelVision.exe" --uninstall-cleanup
```

The last line finds no session and removes the hosts block. You can also delete the lines between `# TUNNELVISION BEGIN` and `# TUNNELVISION END` in the hosts file by hand.

## Known limits

- Browsers using DNS-over-HTTPS (secure DNS) or a VPN can bypass hosts-file blocking. Turn off "Use secure DNS" in your browser if a blocked site still loads.
- Chrome profile blocking works with Google Chrome only, not Brave or Edge.

## Uninstall

Use **Settings > Apps > Installed apps > Tunnel Vision > Uninstall**. Uninstalling is refused while a focus session is running; try again after it ends. The uninstaller removes the hosts lines and both scheduled tasks, then asks whether to delete your presets and settings (default: keep them).

## Privacy

Tunnel Vision makes no network connections, collects nothing and sends nothing anywhere. Everything stays on your PC. See [PRIVACY.md](PRIVACY.md).

## Build from source and run the tests

```powershell
python -m pip install -r requirements.txt
python -B -m unittest test_focus -v
powershell -ExecutionPolicy Bypass -File build.ps1
```

Details, a safe demo mode and the architecture are in [docs/DEVELOPING.md](docs/DEVELOPING.md).

## Code signing policy

Releases are currently **unsigned**. An application to the [SignPath Foundation](https://signpath.org) for free code signing for open-source projects is pending. Until it is approved, verify downloads with `SHA256SUMS.txt`.

Team roles: author, reviewer and approver are all [CaptainLanolin](https://github.com/CaptainLanolin). Every release is built from this repository by GitHub Actions. The full policy is in [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md); the privacy statement is in [PRIVACY.md](PRIVACY.md).

## Security

See [SECURITY.md](SECURITY.md) to report a vulnerability privately.

## License

[MIT](LICENSE) © 2026 CaptainLanolin
