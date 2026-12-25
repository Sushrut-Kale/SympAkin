$ErrorActionPreference = "Stop"
$root = "S:\SympAkin"
Write-Output "=== SympAkin Local Environment Check ==="
Write-Output ("Backend Python (.venv): " + (& "$root\.venv\Scripts\python.exe" --version))
Write-Output ("NLP Worker Python (.venv_nlp): " + (& "$root\.venv_nlp\Scripts\python.exe" --version))
Write-Output ("Node.js: " + (node -v))
Write-Output ("npm: " + (npm -v))

$requiredPaths = @(
  "$root\artifacts\models\ddxplus_bayesian_eig_v3\ddxplus_metadata.json",
  "$root\frontend\package.json",
  "$root\frontend\public\assets\characters\doctor\models\doctor_primary.glb",
  "$root\frontend\public\assets\ASSET_LICENSE_REGISTRY.json"
)
foreach ($p in $requiredPaths) {
  if (Test-Path $p) {
    Write-Output "[OK] $p"
  } else {
    Write-Error "[MISSING] $p"
  }
}
