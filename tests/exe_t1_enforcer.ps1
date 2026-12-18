param([string]$Exe)
$ErrorActionPreference = "Stop"
$sb = Join-Path $env:TEMP ("tv-t1-" + [guid]::NewGuid().ToString("N").Substring(0,8))
New-Item -ItemType Directory $sb | Out-Null
$env:FOCUS_DATA_DIR = $sb
$env:FOCUS_HOSTS = Join-Path $sb "hosts"
Set-Content -Path $env:FOCUS_HOSTS -Value "# sandbox hosts`r`n127.0.0.1 localhost" -Encoding utf8
$now = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0
$state = @{ preset = "T1"; started_ts = $now; end_ts = $now + 10; sites = @("reddit.com"); apps = @("ping.exe"); chrome_profiles = @(); window_titles = @() } | ConvertTo-Json
[IO.File]::WriteAllText((Join-Path $sb "state.json"), $state)
$ping = Start-Process ping -ArgumentList "-t","127.0.0.1" -WindowStyle Hidden -PassThru
Start-Sleep -Milliseconds 500
$t0 = Get-Date
$enf = Start-Process $Exe -ArgumentList "--enforcer" -PassThru
Start-Sleep -Seconds 4
$hosts4 = Get-Content $env:FOCUS_HOSTS -Raw
$pingGone = $null -eq (Get-Process -Id $ping.Id -ErrorAction SilentlyContinue)
"after 4s: hosts has reddit.com = $($hosts4 -match 'reddit\.com'); owned ping gone = $pingGone"
while (((Get-Date) - $t0).TotalSeconds -lt 14) { Start-Sleep -Milliseconds 250 }
$hosts14 = Get-Content $env:FOCUS_HOSTS -Raw
$stateGone = -not (Test-Path (Join-Path $sb "state.json"))
$enfExited = $enf.HasExited
"after 14s: hosts block removed = $(-not ($hosts14 -match 'TUNNELVISION')); state.json gone = $stateGone; enforcer exited = $enfExited (code $($enf.ExitCode))"
if (-not $enf.HasExited) { Stop-Process -Id $enf.Id -Force; "killed leftover enforcer PID $($enf.Id)" }
if (-not $pingGone) { Stop-Process -Id $ping.Id -Force -ErrorAction SilentlyContinue }
"log:"; Get-Content (Join-Path $sb "enforcer.log")
$pass = ($hosts4 -match 'reddit\.com') -and $pingGone -and (-not ($hosts14 -match 'TUNNELVISION')) -and $stateGone -and $enfExited
"T1 PASS = $pass"
