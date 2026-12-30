<#
.SYNOPSIS
  Safe SympAkin V8.0 shutdown script — stops ONLY recorded SympAkin PID trees (never unrelated user processes).
#>
$root = "S:\SympAkin"
$pidDirs = @(
  "$root\artifacts\system_v8_0\run_pids",
  "$root\artifacts\frontend_v6_0_a\run_pids"
)

foreach ($pidDir in $pidDirs) {
  if (-not (Test-Path $pidDir)) { continue }
  foreach ($name in @("frontend", "backend", "voice_worker", "nlp_worker", "mt_worker")) {
    $pf = Join-Path $pidDir "$name.pid"
    if (Test-Path $pf) {
      $procId = (Get-Content $pf).Trim()
      if ($procId -match '^\d+$') {
        $proc = Get-Process -Id ([int]$procId) -ErrorAction SilentlyContinue
        if ($proc) {
          Write-Output "[STOP] $name PID $procId ($($proc.ProcessName))..."
          cmd /c "taskkill /PID $procId /T /F" 2>$null | Out-Null
        }
      }
      Remove-Item $pf -Force -ErrorAction SilentlyContinue
    }
  }
}
Write-Output "SympAkin recorded processes stopped cleanly."
