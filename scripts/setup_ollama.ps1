# Install and prepare Ollama for FWC TalentFlow AI
$ErrorActionPreference = "Stop"

Write-Host "FWC TalentFlow — Ollama setup" -ForegroundColor Cyan

$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if (-not $ollama) {
    $localExe = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
    if (Test-Path $localExe) {
        $env:Path += ";$env:LOCALAPPDATA\Programs\Ollama"
        $ollama = Get-Command ollama -ErrorAction SilentlyContinue
    }
}

if (-not $ollama) {
    Write-Host "Installing Ollama via winget..."
    winget install Ollama.Ollama --accept-package-agreements --accept-source-agreements
    $env:Path += ";$env:LOCALAPPDATA\Programs\Ollama"
}

Write-Host "Starting Ollama serve..."
Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3

$model = "llama3.2"
Write-Host "Pulling model $model (this may take several minutes)..."
ollama pull $model

Write-Host "Verifying..."
ollama list
Invoke-RestMethod -Uri "http://localhost:11434/api/tags" | ConvertTo-Json -Depth 4
Write-Host "Done. Run: python run.py" -ForegroundColor Green
