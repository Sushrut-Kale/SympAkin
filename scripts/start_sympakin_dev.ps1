<#
.SYNOPSIS
  Hardened SympAkin V8.0 offline startup script (zero silent downloads, safe port checks, orphan-free PID tracking).
#>
param(
  [int]$BackendPort = 8000,
  [int]$FrontendPort = 5173,
  [switch]$PrewarmAssociation = $true,
  [switch]$SkipFrontend = $false,
  [switch]$CheckOnly = $false
)

$ErrorActionPreference = "Stop"
$root = "S:\SympAkin"
$pidDir = "$root\artifacts\system_v8_0\run_pids"
New-Item -ItemType Directory -Force -Path $pidDir | Out-Null

function Test-PortInUse([int]$Port) {
  $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
  return [bool]$conn
}

Write-Output "[SympAkin V8.0] Preflight dependency & model check (offline-only)..."
$checks = @(
  @{ Name = "Main venv"; Path = "$root\.venv\Scripts\python.exe" },
  @{ Name = "NLP venv"; Path = "$root\.venv_nlp\Scripts\python.exe" },
  @{ Name = "Voice venv"; Path = "$root\.venv_voice\Scripts\python.exe" },
  @{ Name = "Frozen V3.1 Bayesian weights"; Path = "$root\artifacts\models\ddxplus_bayesian_eig_v3\model_weights.npz" },
  @{ Name = "Frozen V3.1 metadata"; Path = "$root\artifacts\models\ddxplus_bayesian_eig_v3\ddxplus_metadata.json" },
  @{ Name = "Kokoro-82M TTS ONNX"; Path = "$root\artifacts\voice_v7_0_a\models\tts\kokoro_v1_0\kokoro-v1.0.onnx" },
  @{ Name = "Whisper EN ASR"; Path = "$root\artifacts\voice_v7_0_a\models\asr\whisper-small.en\config.json" },
  @{ Name = "Categorical V8.0 Registry"; Path = "$root\artifacts\system_v8_0\indexes\categorical_value_localization_registry.json" }
)
$missing = @()
foreach ($c in $checks) {
  if (-not (Test-Path $c.Path)) {
    $missing += "$($c.Name): $($c.Path)"
    Write-Output "  [MISSING] $($c.Name)"
  } else {
    Write-Output "  [OK]      $($c.Name)"
  }
}
if ($missing.Count -gt 0) {
  throw "Missing required offline SympAkin artifacts (refusing silent download): $($missing -join '; ')"
}
if ($CheckOnly) {
  Write-Output "[SympAkin V8.0] CheckOnly completed cleanly."
  exit 0
}

$tStart = Get-Date
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:HF_HUB_DISABLE_TELEMETRY = "1"
$env:DO_NOT_TRACK = "1"

# Port conflict detection (never kills unrelated user processes!)
$bePidFile = "$pidDir\backend.pid"
if ((Test-Path $bePidFile) -and (Get-Process -Id (Get-Content $bePidFile) -ErrorAction SilentlyContinue)) {
  Write-Output "[OK] SympAkin Backend already running (PID $(Get-Content $bePidFile))."
} elseif (Test-PortInUse $BackendPort) {
  $owner = (Get-NetTCPConnection -LocalPort $BackendPort -State Listen | Select-Object -First 1).OwningProcess
  throw "Port $BackendPort is already in use by PID $owner. Refusing to kill an unrelated process. Pass -BackendPort <free_port>."
} else {
  $env:SYMPAKIN_NLP_AUTO_SPAWN = "1"
  $env:SYMPAKIN_NLP_LICENSE_PROFILE = "research_only"
  $env:SYMPAKIN_PREWARM_ASSOCIATION = if ($PrewarmAssociation) { "1" } else { "0" }
  $env:SYMPAKIN_ALLOWED_ORIGINS = "http://127.0.0.1:$FrontendPort,http://localhost:$FrontendPort,http://127.0.0.1:4173,http://localhost:4173"

  $beProc = Start-Process -FilePath "$root\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "$BackendPort" `
    -WorkingDirectory $root `
    -RedirectStandardOutput "$pidDir\backend_stdout.log" `
    -RedirectStandardError "$pidDir\backend_stderr.log" `
    -PassThru
  $beProc.Id | Set-Content $bePidFile
  Write-Output "[START] Backend PID $($beProc.Id) on http://127.0.0.1:$BackendPort"
}

if (-not $SkipFrontend) {
  $fePidFile = "$pidDir\frontend.pid"
  if ((Test-Path $fePidFile) -and (Get-Process -Id (Get-Content $fePidFile) -ErrorAction SilentlyContinue)) {
    Write-Output "[OK] SympAkin Frontend already running (PID $(Get-Content $fePidFile))."
  } elseif (Test-PortInUse $FrontendPort) {
    $owner = (Get-NetTCPConnection -LocalPort $FrontendPort -State Listen | Select-Object -First 1).OwningProcess
    throw "Port $FrontendPort is already in use by PID $owner. Refusing to kill an unrelated process. Pass -FrontendPort <free_port>."
  } else {
    $env:SYMPAKIN_BACKEND_URL = "http://127.0.0.1:$BackendPort"
    $feProc = Start-Process -FilePath "npm.cmd" `
      -ArgumentList "run", "dev", "--", "--port", "$FrontendPort" `
      -WorkingDirectory "$root\frontend" `
      -RedirectStandardOutput "$pidDir\frontend_stdout.log" `
      -RedirectStandardError "$pidDir\frontend_stderr.log" `
      -PassThru
    $feProc.Id | Set-Content $fePidFile
    Write-Output "[START] Frontend PID $($feProc.Id) on http://127.0.0.1:$FrontendPort"
  }
}

$ready = $false
for ($i = 0; $i -lt 45; $i++) {
  try {
    $res = Invoke-RestMethod -Uri "http://127.0.0.1:$BackendPort/health/ready" -TimeoutSec 2
    if ($res.status -eq "ready") {
      $elapsed = [math]::Round(((Get-Date) - $tStart).TotalSeconds, 2)
      Write-Output "[READY] Backend operational in ${elapsed}s (model=$($res.model_loaded))"
      $ready = $true
      break
    }
  } catch {}
  Start-Sleep -Seconds 1
}
if (-not $ready) {
  Write-Warning "Backend did not report READY within 45s. Inspect $pidDir\backend_stderr.log."
  exit 1
}

Write-Output ""
Write-Output "SympAkin V8.0 Offline Consultation: http://127.0.0.1:$FrontendPort"
Write-Output "Safe shutdown: S:\SympAkin\scripts\stop_sympakin_dev.ps1"
