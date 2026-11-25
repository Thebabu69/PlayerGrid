$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $scriptDir ".venv\Scripts\python.exe"
$python = if (Test-Path $venvPython) { $venvPython } else { "python" }

function Get-RequiredCommandPath {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name
    )

    $command = Get-Command $Name -ErrorAction SilentlyContinue
    if (-not $command) {
        throw "Benoetigtes Tool '$Name' wurde nicht gefunden."
    }
    return $command.Source
}

function Ensure-Package {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ModuleName,
        [string]$PackageName = $ModuleName
    )

    & $python -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('$ModuleName') else 1)" *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "$PackageName fehlt, installiere..." -ForegroundColor Yellow
        & $python -m pip install $PackageName
        if ($LASTEXITCODE -ne 0) {
            throw "Installation von '$PackageName' ist fehlgeschlagen."
        }
    }
}

Ensure-Package -ModuleName "PyInstaller" -PackageName "pyinstaller"
Ensure-Package -ModuleName "flet"
Ensure-Package -ModuleName "flet_video" -PackageName "flet-video"
Ensure-Package -ModuleName "requests"
Ensure-Package -ModuleName "flask"
Ensure-Package -ModuleName "curl_cffi" -PackageName "curl-cffi"
Ensure-Package -ModuleName "pystray"
Ensure-Package -ModuleName "PIL" -PackageName "Pillow"

$ffmpegPath = Get-RequiredCommandPath -Name "ffmpeg"
$ytDlpPath = Get-RequiredCommandPath -Name "yt-dlp"
$roomcardsWebPath = Join-Path $scriptDir "src\roomcards\web"
if (-not (Test-Path $roomcardsWebPath)) {
    throw "Roomcards-Web-Assets wurden nicht gefunden: $roomcardsWebPath"
}

Write-Host "Verwende Python: $python"
Write-Host "ffmpeg: $ffmpegPath"
Write-Host "yt-dlp: $ytDlpPath"

Push-Location $scriptDir
try {
    & $python -m PyInstaller `
        --noconfirm `
        --clean `
        --onefile `
        --windowed `
        --name "PlayerGrid" `
        --collect-all "flet" `
        --collect-all "flet_video" `
        --collect-all "requests" `
        --collect-all "flask" `
        --collect-all "curl_cffi" `
        --collect-all "pystray" `
        --collect-all "PIL" `
        --add-data "$roomcardsWebPath;src\roomcards\web" `
        --add-binary "$ffmpegPath;." `
        --add-binary "$ytDlpPath;." `
        ".\src\player\__main__.py"
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller-Build fehlgeschlagen."
    }
}
finally {
    Pop-Location
}

$exePath = Join-Path $scriptDir "dist\PlayerGrid.exe"
if (-not (Test-Path $exePath)) {
    throw "Build beendet, aber $exePath wurde nicht erzeugt."
}

Write-Host "Fertig: .\dist\PlayerGrid.exe" -ForegroundColor Green
