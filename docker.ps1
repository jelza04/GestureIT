# Runs GestureIT in Docker.   .\docker.ps1 [up|down|logs|rebuild]
#
# Docker cannot read OneDrive "online-only" placeholder files, so the project is first
# copied to a normal folder (%LOCALAPPDATA%\GestureIT-docker) and built from there.
param([ValidateSet("up", "down", "logs", "rebuild")][string]$cmd = "up")
$ErrorActionPreference = "Stop"
$src   = $PSScriptRoot
$stage = Join-Path $env:LOCALAPPDATA "GestureIT-docker"

docker info *> $null
if ($LASTEXITCODE -ne 0) { Write-Host "Docker is not running - start Docker Desktop and try again."; exit 1 }

if ($cmd -in "up", "rebuild") {
    Write-Host "Copying project to $stage ..."
    robocopy $src $stage /MIR /XD venv node_modules dist data models __pycache__ .git `
        /XF *.pyc *.docx .cache /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { Write-Host "Copy failed (robocopy code $LASTEXITCODE)"; exit 1 }
}

Push-Location $stage
try {
    switch ($cmd) {
        "up"      { docker compose -p gestureit up -d --build
                    if ($LASTEXITCODE -eq 0) { Write-Host "GestureIT is running: http://localhost:8000"; Start-Process "http://localhost:8000" } }
        "rebuild" { docker compose -p gestureit build --no-cache; docker compose -p gestureit up -d }
        "down"    { docker compose -p gestureit down; Write-Host "Stopped. History and Spotify login are kept." }
        "logs"    { docker compose -p gestureit logs -f --tail 100 }
    }
} finally { Pop-Location }
