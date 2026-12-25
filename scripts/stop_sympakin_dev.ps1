$root = "S:\SympAkin"
$pidDir = "$root\artifacts\frontend_v6_0_a\run_pids"

foreach ($name in @("frontend", "backend")) {
  $pf = Join-Path $pidDir "$name.pid"
  if (Test-Path $pf) {
    $procId = (Get-Content $pf).Trim()
    if ($procId -match '^\d+$') {
      Write-Output "Stopping $name (PID $procId)..."
      cmd /c "taskkill /PID $procId /T /F" 2>$null | Out-Null
    }
    Remove-Item $pf -Force -ErrorAction SilentlyContinue
  }
}
Write-Output "SympAkin local dev servers stopped cleanly."
