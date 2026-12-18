# Renders marketing screenshots of the mock UI (ui/index.html in a plain browser, no real data) with headless
# Edge, or headless Chrome if Edge produces no image. Both use a throwaway profile folder.
# Output: docs/assets/*.png
param([string]$Out = (Join-Path $PSScriptRoot "..\docs\assets"))
$ErrorActionPreference = "Stop"
$browsers = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
              "$env:ProgramFiles\Google\Chrome\Application\chrome.exe") | Where-Object { Test-Path $_ }
if (-not $browsers) { throw "Neither Edge nor Chrome found" }
New-Item -ItemType Directory $Out -Force | Out-Null
$Out = (Resolve-Path $Out).Path
$index = ((Resolve-Path (Join-Path $PSScriptRoot "..\ui\index.html")).Path -replace "\\", "/") -replace " ", "%20"
$profile = Join-Path $env:TEMP ("tv-edge-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
$shots = @(
  @{ name = "idle-space";  hash = "shot=idle&theme=space&a1=c084fc&a2=f472b6" },
  @{ name = "idle-aurora"; hash = "shot=idle&theme=aurora&a1=8b5cf6&a2=22d3ee" },
  @{ name = "idle-hud";    hash = "shot=idle&theme=hud&a1=00f0ff&a2=ff2bd6" },
  @{ name = "active";      hash = "shot=active&theme=space&a1=c084fc&a2=f472b6" },
  @{ name = "presets";     hash = "shot=presets&theme=space&a1=c084fc&a2=f472b6" },
  @{ name = "profiles";    hash = "shot=profiles&theme=space&a1=c084fc&a2=f472b6" },
  @{ name = "settings";    hash = "shot=settings&theme=space&a1=c084fc&a2=f472b6" },
  @{ name = "confirm";     hash = "shot=confirm&theme=space&a1=c084fc&a2=f472b6" }
)
foreach ($s in $shots) {
  $png = Join-Path $Out ($s.name + ".png")
  $url = "file:///$index#$($s.hash)"
  Remove-Item $png -ErrorAction SilentlyContinue
  foreach ($b in $browsers) {
    Start-Process $b -Wait -ArgumentList "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
      "--user-data-dir=$profile", "--window-size=1100,760", "--virtual-time-budget=5000", "--screenshot=`"$png`"", $url
    if (Test-Path $png) { break }
  }
  if (-not (Test-Path $png)) { throw "no screenshot produced for $($s.name)" }
  "{0,-12} {1,8:N0} bytes  ({2})" -f $s.name, (Get-Item $png).Length, (Split-Path $b -Leaf)
}
Remove-Item $profile -Recurse -Force -ErrorAction SilentlyContinue
