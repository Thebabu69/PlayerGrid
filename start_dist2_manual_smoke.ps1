$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$exePath = Join-Path $scriptDir "dist\PlayerGrid.exe"

if (-not (Test-Path $exePath)) {
    throw "dist\PlayerGrid.exe wurde nicht gefunden. Bitte zuerst .\build_player_exe.ps1 ausfuehren."
}

$smokeRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("playergrid-dist2-smoke-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $smokeRoot | Out-Null

$previewPath = Join-Path $smokeRoot "preview.svg"
$previewSvg = @'
<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" viewBox="0 0 640 360">
  <rect width="640" height="360" fill="#111827"/>
  <rect x="20" y="20" width="600" height="320" rx="20" fill="#1f2937" stroke="#60a5fa" stroke-width="4"/>
  <text x="320" y="150" text-anchor="middle" fill="#f9fafb" font-family="Segoe UI, Arial, sans-serif" font-size="28">PlayerGrid DIST2 Smoke</text>
  <text x="320" y="195" text-anchor="middle" fill="#93c5fd" font-family="Segoe UI, Arial, sans-serif" font-size="18">Lokale Roomcards-Fixture</text>
  <text x="320" y="235" text-anchor="middle" fill="#d1d5db" font-family="Segoe UI, Arial, sans-serif" font-size="16">Live und Download verwenden einen HLS-Teststream.</text>
</svg>
'@
[System.IO.File]::WriteAllText($previewPath, $previewSvg, [System.Text.Encoding]::UTF8)

$previewUri = ([System.Uri](Resolve-Path $previewPath).ProviderPath).AbsoluteUri
$sampleMasterUrl = "https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8"

$payload = @{
    total_count = 2
    rooms = @(
        @{
            username = "dist2_live"
            subject = "Lokaler DIST2-Smoke fuer Live-Start"
            location = "Smoke"
            country = "Local Fixture"
            tags = @("latina", "lush", "dance")
            num_users = 123
            img = $previewUri
            room_url = "https://example.com/dist2/live"
            playback_source = $sampleMasterUrl
            download_source = $sampleMasterUrl
        },
        @{
            username = "dist2_download"
            subject = "Lokaler DIST2-Smoke fuer Download-Flow"
            location = "Smoke"
            country = "Local Fixture"
            tags = @("milf", "download")
            num_users = 77
            img = $previewUri
            room_url = "https://example.com/dist2/download"
            playback_source = $sampleMasterUrl
            download_source = $sampleMasterUrl
        }
    )
}

$feedPath = Join-Path $smokeRoot "roomcards-smoke.json"
$payload | ConvertTo-Json -Depth 6 | Set-Content -Path $feedPath -Encoding UTF8

Write-Host "Smoke-Fixture: $feedPath" -ForegroundColor Cyan
Write-Host "Starte dist\PlayerGrid.exe mit geoeffneten Roomcards..." -ForegroundColor Cyan
Write-Host ""
Write-Host "Manuelle DIST2B-Pruefung:" -ForegroundColor Yellow
Write-Host "  1. Roomcards muessen direkt sichtbar sein."
Write-Host "  2. Suche nach 'lush' muss Treffer filtern."
Write-Host "  3. 'Live starten' auf dist2_live muss ein Player-Fenster oeffnen."
Write-Host "  4. 'Download' muss im Hauptfenster den Download-Dialog vorbefuellen."
Write-Host "  5. Download-Start muss aus der gepackten App heraus anlaufen."
Write-Host ""

Start-Process -FilePath $exePath -ArgumentList @(
    "--open-roomcards",
    "--roomcard-feed-url", $feedPath
)
