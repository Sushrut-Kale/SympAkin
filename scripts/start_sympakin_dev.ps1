param(
  [int]$BackendPort = 8000,
  [int]$FrontendPort = 5173,
  [switch]$PrewarmAssociation = $true
)

$ErrorActionPreference = "Stop"
$root = "S:\SympAkin"
$pidDir = "$root\artifacts\frontend_v6_0_a\run_pids"
New-Item -ItemType Directory -Force -Path $pidDir | Out-Null

# Check if already running cleanly before launching duplicates
$bePidFile = "$pidDir\backend.pid"
$fePidFile = "$pidDir\frontend.pid"

if ((Test-Path $bePidFile) -and (Get-Process -Id (Get-Content $bePidFile) -ErrorAction SilentlyContinue)) {
  Write-Output "Backend already running cleanly (PID $(Get-Content $bePidFile)). Skipping duplicate start."
} else {
  $env:SYMPAKIN_NLP_AUTO_SPAWN = "1"
  $env:SYMPAKIN_NLP_LICENSE_PROFILE = "research_only"
  $env:SYMPAKIN_PREWARM_ASSOCIATION = if ($PrewarmAssociation) { "1" } else { "0" }
  $env:SYMPAKIN_ALLOWED_ORIGINS = "http://127.0.0.1:$FrontendPort,http://localhost:$FrontendPort,http://127.0.0.1:4173,http://localhost:4173"
  $env:HF_HUB_OFFLINE = "1"
  $env:TRANSFORMERS_OFFLINE = "1"

  $beProc = Start-Process -FilePath "$root\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "$BackendPort" `
    -WorkingDirectory $root `
    -RedirectStandardOutput "$pidDir\backend_stdout.log" `
    -RedirectStandardError "$pidDir\backend_stderr.log" `
    -PassThru
  $beProc.Id | Set-Content $bePidFile
  Write-Output "Started local SympAkin Backend (PID $($beProc.Id)) on http://127.0.0.1:$BackendPort"
}

if ((Test-Path $fePidFile) -and (Get-Process -Id (Get-Content $fePidFile) -ErrorAction SilentlyContinue)) {
  Write-Output "Frontend already running cleanly (PID $(Get-Content $fePidFile))."
} else {
  $env:SYMPAKIN_BACKEND_URL = "http://127.0.0.1:$BackendPort"
  $feProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "--port", "$FrontendPort" `
    -WorkingDirectory "$root\frontend" `
    -RedirectStandardOutput "$pidDir\frontend_stdout.log" `
    -RedirectStandardError "$pidDir\frontend_stderr.log" `
    -PassThru
  $feProc.Id | Set-Content $fePidFile
  Write-Output "Started local SympAkin Frontend (PID $($feProc.Id)) on http://127.0.0.1:$FrontendPort"
}

# Wait briefly for /health/ready
for ($i = 0; $i -lt 30; $i++) {
  try {
    $res = Invoke-RestMethod -Uri "http://127.0.0.1:$BackendPort/health/ready" -TimeoutSec 2
    if ($res.status -eq "ready") {
      Write-Output "Backend Health: READY ($($res.model_loaded))"
      break
    }
  } catch {}
  Start-Sleep -Seconds 1
}

Write-Output ""
Write-Output "SympAkin Local Consultation URL: http://127.0.0.1:$FrontendPort"
Write-Output "Stop with: S:\SympAkin\scripts\stop_sympakin_dev.ps1"
