param([string]$Exe, [string]$Out, [switch]$SecondLaunch)
$ErrorActionPreference = "Stop"
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @"
using System; using System.Runtime.InteropServices; using System.Drawing; using System.Drawing.Imaging;
public static class Snap {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint f);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  public static string Capture(IntPtr h, string path) {
    RECT r; GetWindowRect(h, out r);
    int w = r.R - r.L, ht = r.B - r.T;
    using (var bmp = new Bitmap(w, ht)) using (var g = Graphics.FromImage(bmp)) {
      IntPtr hdc = g.GetHdc(); PrintWindow(h, hdc, 2); g.ReleaseHdc(hdc);
      bmp.Save(path, ImageFormat.Png);
    }
    return w + "x" + ht;
  }
}
"@
$sb = Join-Path $env:TEMP ("tv-t2-" + [guid]::NewGuid().ToString("N").Substring(0,8))
New-Item -ItemType Directory $sb | Out-Null
$env:FOCUS_DATA_DIR = $sb
$env:FOCUS_HOSTS = Join-Path $sb "hosts"
$env:FOCUS_DEMO = "1"
$title = "Tunnel Vision - Focus Enhancer"
$p = Start-Process $Exe -PassThru
$h = [IntPtr]::Zero
for ($i = 0; $i -lt 60 -and $h -eq [IntPtr]::Zero; $i++) { Start-Sleep -Milliseconds 500; $h = [Snap]::FindWindow([NullString]::Value, $title) }
if ($h -eq [IntPtr]::Zero) { "T2: window not found; process exited = $($p.HasExited) code $($p.ExitCode)"; if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }; exit 1 }
$wpid = 0; [Snap]::GetWindowThreadProcessId($h, [ref]$wpid) | Out-Null
"T2: window found, owner PID $wpid (launched PID $($p.Id))"
Start-Sleep -Seconds 4
"captured " + [Snap]::Capture($h, $Out)
if ($SecondLaunch) {
  $p2 = Start-Process $Exe -PassThru
  Start-Sleep -Seconds 4
  $gui = @(Get-CimInstance Win32_Process -Filter "Name='TunnelVision.exe'" | Where-Object { $_.ProcessId -in @($p.Id, $p2.Id) -or $_.ParentProcessId -in @($p.Id, $p2.Id) })
  "T3: second launch exited = $($p2.HasExited) (code $($p2.ExitCode)); TunnelVision.exe processes from this test still running: $($gui.Count) -> PIDs $($gui.ProcessId -join ',')"
  "T3 PASS = $($p2.HasExited -and -not $p.HasExited)"
  if (-not $p2.HasExited) { Stop-Process -Id $p2.Id -Force }
}
Stop-Process -Id $p.Id -Force
Start-Sleep -Milliseconds 800
$left = @(Get-CimInstance Win32_Process -Filter "Name='TunnelVision.exe'")
"TunnelVision.exe left after cleanup: $($left.Count)"
"sandbox files: " + ((Get-ChildItem $sb).Name -join ", ")
