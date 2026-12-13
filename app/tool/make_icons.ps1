# Renders tool/icon.html into the PWA icons in web/ using headless Microsoft Edge.
# Run from the app folder:  powershell -File tool/make_icons.ps1
$ErrorActionPreference = 'Continue'  # Edge prints harmless warnings to stderr
$edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$app = Split-Path -Parent $PSScriptRoot
$src = ([System.Uri](Join-Path $PSScriptRoot 'icon.html')).AbsoluteUri
New-Item -ItemType Directory -Force (Join-Path $app 'web\icons') | Out-Null

$targets = @(
  @{ file = 'web\icons\Icon-192.png'; size = 192; query = '' },
  @{ file = 'web\icons\Icon-512.png'; size = 512; query = '' },
  @{ file = 'web\icons\Icon-maskable-192.png'; size = 192; query = '?maskable=1' },
  @{ file = 'web\icons\Icon-maskable-512.png'; size = 512; query = '?maskable=1' },
  @{ file = 'web\icons\apple-touch-icon.png'; size = 180; query = '?maskable=1' },
  @{ file = 'web\favicon.png'; size = 64; query = '' }
)

foreach ($t in $targets) {
  $out = Join-Path $app $t.file
  # Headless Edge has a minimum window width, so always render 512x512 and scale the pixels.
  $scale = [string]::Format([Globalization.CultureInfo]::InvariantCulture, '{0:0.######}', $t.size / 512)
  $edgeArgs = "--headless --disable-gpu --hide-scrollbars --force-device-scale-factor=$scale " +
    "--window-size=512,512 `"--screenshot=$out`" `"$src$($t.query)`""
  Start-Process -FilePath $edge -ArgumentList $edgeArgs -Wait -WindowStyle Hidden
  Write-Output "$($t.file) $((Get-Item $out).Length) bytes"
}
