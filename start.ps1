# Starts GestureIT: loads Spotify keys from spotify.env (if present), then runs the backend,
# which also serves the dashboard at http://localhost:8000. Press Ctrl+C to stop.
$root = $PSScriptRoot
$envFile = Join-Path $root "spotify.env"
if (Test-Path $envFile) {
    Get-Content $envFile | Where-Object { $_ -match '^\s*([^#=\s]+)\s*=\s*(.+?)\s*$' } | ForEach-Object {
        Set-Item -Path "env:$($Matches[1])" -Value $Matches[2]
    }
    Write-Host "Spotify keys loaded from spotify.env"
} else {
    Write-Host "No spotify.env found - Spotify tile will be off (media keys still work)"
}

$dist = Join-Path $root "frontend\dist\index.html"
if (-not (Test-Path $dist)) {
    Write-Host "Dashboard not built yet - building it once..."
    Push-Location (Join-Path $root "frontend")
    npm install; npm run build
    Pop-Location
}

Set-Location (Join-Path $root "backend")
Start-Process "http://localhost:8000"
& ".\venv\Scripts\python.exe" -m uvicorn app.main:app --port 8000
