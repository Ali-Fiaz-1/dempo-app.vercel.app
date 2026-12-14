# Adds the two secret settings to the Vercel project dempo-api-staging (Production environment).
# - DATABASE_URL: read from backend\.env.neon (the Neon staging database)
# - SECRET_KEY:   a new random key generated on this PC
# Neither value is printed. Run from the backend folder after `vercel link`:
#   powershell -ExecutionPolicy Bypass -File .\scripts\set-vercel-secrets.ps1
$ErrorActionPreference = 'Stop'
$backend = Split-Path -Parent $PSScriptRoot
Set-Location $backend

$envFile = Join-Path $backend '.env.neon'
if (-not (Test-Path $envFile)) { throw "backend\.env.neon not found. Save the Neon connection string there first." }
$line = (Get-Content $envFile | Where-Object { $_ -match '^DATABASE_URL=' } | Select-Object -First 1)
if (-not $line) { throw "No DATABASE_URL= line in backend\.env.neon." }
$databaseUrl = $line.Substring('DATABASE_URL='.Length).Trim()

$python = Join-Path $backend '.venv\Scripts\python.exe'
$secretKey = (& $python -c "import secrets; print(secrets.token_urlsafe(48))").Trim()

# Find the Vercel CLI even when this terminal was opened before it was installed (PATH not refreshed).
$candidates = @(
  (Get-Command vercel.cmd -ErrorAction SilentlyContinue).Source,
  $(if ($env:APPDATA) { Join-Path $env:APPDATA 'npm\vercel.cmd' }),
  $(if ($env:USERPROFILE) { Join-Path $env:USERPROFILE 'AppData\Roaming\npm\vercel.cmd' }),
  "C:\Users\$env:USERNAME\AppData\Roaming\npm\vercel.cmd",
  $(try { Join-Path ((& npm.cmd prefix -g 2>$null) | Select-Object -Last 1) 'vercel.cmd' } catch { $null })
) | Where-Object { $_ } | Select-Object -Unique
$vercel = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $vercel) { throw ("Vercel CLI not found. Looked in:`n  " + ($candidates -join "`n  ")) }
Write-Output "Using Vercel CLI: $vercel"

function Set-VercelSecret([string]$name, [string]$value) {
  # The value goes in through stdin, never on screen. --force replaces an existing value.
  # Vercel writes progress to stderr, so do not treat that as a PowerShell error.
  $previous = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  $value | & $vercel env add $name production --sensitive --force 2>$null | Out-Null
  $code = $LASTEXITCODE
  $ErrorActionPreference = $previous
  if ($code -ne 0) { throw "Could not set $name on Vercel (exit code $code)." }
  Write-Output "Set $name"
}

Set-VercelSecret 'DATABASE_URL' $databaseUrl
Set-VercelSecret 'SECRET_KEY' $secretKey
Remove-Variable databaseUrl, secretKey, line
Write-Output 'Done. Both secrets are stored in Vercel (Production).'
