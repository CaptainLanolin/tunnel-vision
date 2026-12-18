# Code signing policy

**Status: pending approval.** Releases are currently unsigned. An application for free code signing has been submitted to, or is being prepared for, the SignPath Foundation. Once approved, Windows releases will carry this attribution:

> Free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org).

Until then, verify each download against `SHA256SUMS.txt` on its release page.

## What gets signed

Only this project's own files: `TunnelVision.exe` and the installer `TunnelVision-Setup-<version>.exe`. Third-party files bundled with the app (Python runtime, pywebview and Microsoft's WebView2 SDK libraries) are not re-signed by this project.

## Team roles

| Role | Who |
|---|---|
| Author (commits to the repository) | [CaptainLanolin](https://github.com/CaptainLanolin) |
| Reviewer (reviews changes from other contributors) | [CaptainLanolin](https://github.com/CaptainLanolin) |
| Approver (approves each signing request) | [CaptainLanolin](https://github.com/CaptainLanolin) |

All team members use multi-factor authentication on GitHub, and will on SignPath.

## Release process

1. Changes reach `main` only through commits by the author or reviewed pull requests from contributors.
2. A release is a `v*` tag on `main`. GitHub Actions ([build.yml](.github/workflows/build.yml)) builds the exe and installer from that tag on a clean Windows runner, runs the unit tests, and publishes the release with SHA-256 checksums.
3. After approval, each release build will be submitted to SignPath from CI, and the approver approves every signing request manually.
4. Signed files carry the product name "Tunnel Vision" and the release version in their file metadata.

## Privacy

See [PRIVACY.md](PRIVACY.md). This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

## System changes

Tunnel Vision edits the hosts file, closes programs chosen by the user, and creates two scheduled tasks, only as configured by the user. The installer explains these changes on a dedicated page before installing, and the uninstaller reverses them.
