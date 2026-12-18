Locked focus sessions for Windows 10 and 11: block websites, programs and Chrome profiles until the timer ends.

## What's new in 1.0.1

- The installer now includes `THIRD_PARTY_NOTICES.txt`, the license notices for Python, pywebview, the Microsoft Edge WebView2 SDK and the other bundled components. Version 1.0.0 shipped without it.
- No changes to how the app works.

## Features

- Block websites (hosts file, including `www.` and IPv6), programs (by name or by path with `*` wildcards), Chrome profiles, and windows by title.
- Locked sessions with no stop button that survive closing the window and restarting the PC.
- Presets, 25/50/90-minute and 2-hour sessions, custom lengths, and 10, 15 and 30-second test sessions.
- Escalating confirmations for long sessions.
- Three themes (Deep Space, Aurora Glass, Neon HUD) with ten color schemes or your own colors.
- Single installer with a clean uninstaller. Uninstalling is refused while a session is running.

## Unsigned release: SmartScreen

This release is not code-signed yet (a SignPath Foundation application is pending). Windows SmartScreen may say "Windows protected your PC": click **More info**, then **Run anyway**. Check the download against the checksums below first:

```powershell
Get-FileHash .\TunnelVision-Setup.exe -Algorithm SHA256
```

## What it changes on your PC

During a session it adds lines between `# TUNNELVISION BEGIN` and `# TUNNELVISION END` to the hosts file, closes the programs and Chrome profiles in your preset, and uses two scheduled tasks (`TunnelVisionResume` to resume after a restart, `TunnelVisionStartup` for "Start with Windows"). All of it is undone when a session ends or on uninstall. It makes no network connections.

## Code signing policy

Releases are currently unsigned; an application to the SignPath Foundation for free open-source code signing is pending. Team roles (author, reviewer, approver: CaptainLanolin), the release process and the privacy statement are in the [code signing policy](https://captainlanolin.github.io/tunnel-vision/code-signing-policy.html) and [privacy statement](https://captainlanolin.github.io/tunnel-vision/privacy.html).
