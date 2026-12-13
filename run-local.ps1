# Starts DEMPO locally: the API on http://localhost:8000 and the web app on http://localhost:5000.
# Run from the repository folder:  powershell -ExecutionPolicy Bypass -File .\run-local.ps1
# Add -Rebuild to rebuild the Flutter app first (needed after changing app code).
param([switch]$Rebuild)

$root = $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
$flutter = 'C:\src\flutter\bin\flutter.bat'
$web = Join-Path $root 'app\build\web'

if (-not (Test-Path $python)) {
  Write-Error "Backend virtual environment not found. See README.md, 'Backend without Docker'."
  exit 1
}

if ($Rebuild -or -not (Test-Path (Join-Path $web 'index.html'))) {
  Write-Output 'Building the web app (takes a few minutes)...'
  Push-Location (Join-Path $root 'app')
  & $flutter build web --release --no-wasm-dry-run
  Pop-Location
}

# Each server gets its own window; close the window to stop it.
Start-Process powershell -WorkingDirectory (Join-Path $root 'backend') -ArgumentList @(
  '-NoExit', '-Command', "`$host.UI.RawUI.WindowTitle = 'DEMPO API :8000'; & '$python' -m uvicorn app.main:app --port 8000 --reload"
)
Start-Process powershell -WorkingDirectory $root -ArgumentList @(
  '-NoExit', '-Command', "`$host.UI.RawUI.WindowTitle = 'DEMPO web :5000'; & '$python' -m http.server 5000 --directory '$web'"
)

Start-Sleep -Seconds 4
Start-Process 'http://localhost:5000'
Write-Output 'DEMPO is starting: app http://localhost:5000 · API docs http://localhost:8000/docs'
