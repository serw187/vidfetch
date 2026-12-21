# setup_venv.ps1 — Windows
$ErrorActionPreference = "Stop"

Write-Host "==> Checking for uv..."
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "uv not found. Installing via official installer..."
    Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
}

Write-Host "==> Creating virtualenv and installing dependencies..."
uv sync --all-extras

Write-Host "==> Done. Activate with:  .venv\Scripts\Activate.ps1"
