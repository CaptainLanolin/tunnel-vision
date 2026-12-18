# Unattended installer tests: per-user silent install into a temp folder, sandboxed data and hosts file.
param([string]$Setup, [string]$T2Script)
$ErrorActionPreference = "Stop"
$root = Join-Path $env:TEMP ("tv-inst-" + [guid]::NewGuid().ToString("N").Substring(0,8))
$dir = Join-Path $root "tv-install"
$sb = Join-Path $root "data"
New-Item -ItemType Directory $sb -Force | Out-Null
$env:FOCUS_DATA_DIR = $sb
$env:FOCUS_HOSTS = Join-Path $sb "hosts"
Remove-Item Env:FOCUS_DEMO -ErrorAction SilentlyContinue
$base = "# sandbox`r`n127.0.0.1 localhost`r`n"
[IO.File]::WriteAllText($env:FOCUS_HOSTS, $base)

$p = Start-Process $Setup -ArgumentList "/CURRENTUSER","/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART","/NOICONS","/TASKS=""""","/DIR=""$dir""" -PassThru -Wait
"install exit code: $($p.ExitCode)"
$exe = Join-Path $dir "TunnelVision.exe"
"installed exe exists: $(Test-Path $exe)"
$unins = Join-Path $dir "unins000.exe"
"uninstaller exists: $(Test-Path $unins)"
"third-party notices installed: $(Test-Path (Join-Path $dir "THIRD_PARTY_NOTICES.txt")); LICENSE installed: $(Test-Path (Join-Path $dir "LICENSE.txt"))"

if ($T2Script) {
  & $T2Script -Exe $exe -Out (Join-Path $root "installed-t2.png")
  # the T2 script sets its own sandbox variables process-wide; restore ours
  $env:FOCUS_DATA_DIR = $sb
  $env:FOCUS_HOSTS = Join-Path $sb "hosts"
  Remove-Item Env:FOCUS_DEMO -ErrorAction SilentlyContinue
}

# Uninstall with an active session: must be refused and files must stay.
$now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
[IO.File]::WriteAllText((Join-Path $sb "state.json"), (@{preset="T";started_ts=$now;end_ts=$now+600;sites=@("reddit.com");apps=@();chrome_profiles=@();window_titles=@()} | ConvertTo-Json))
$u1 = Start-Process $unins -ArgumentList "/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART" -PassThru -Wait
Start-Sleep -Seconds 3
"uninstall during session: exit code $($u1.ExitCode); exe still there = $(Test-Path $exe)"

# Without a session: must remove the folder.
Remove-Item (Join-Path $sb "state.json")
[IO.File]::WriteAllText($env:FOCUS_HOSTS, $base + "# TUNNELVISION BEGIN`r`n127.0.0.1 reddit.com`r`n# TUNNELVISION END`r`n")
$u2 = Start-Process $unins -ArgumentList "/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART" -PassThru -Wait
for ($i = 0; $i -lt 30 -and (Test-Path $dir); $i++) { Start-Sleep -Milliseconds 500 }  # uninstaller finishes from a temp copy
"uninstall without session: exit code $($u2.ExitCode); folder removed = $(-not (Test-Path $dir)); sandbox hosts cleaned = $([IO.File]::ReadAllText($env:FOCUS_HOSTS) -eq $base)"
$key = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{42A758A8-8642-48E5-8A49-AFA880654A10}_is1"
"per-user uninstall registry key removed = $(-not (Test-Path $key))"
"TunnelVision.exe left running: " + @(Get-CimInstance Win32_Process -Filter "Name='TunnelVision.exe'").Count
"work folder: $root"
