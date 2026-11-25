$ErrorActionPreference = "Stop"

$passedArgs = @($args)
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $scriptDir ".venv\Scripts\python.exe"

if (Test-Path $venvPython) {
  $python = $venvPython
  Write-Host "Verwende .venv: $python"
}
else {
  $python = "python"
  Write-Host "Keine .venv gefunden, verwende globales Python."
}

try {
  & $python -c "import flet, flet_video, requests" | Out-Null
}
catch {
  Write-Host "flet / flet-video / requests fehlt, installiere..."
  & $python -m pip install flet flet-video requests
}

Write-Host "Starte Player-App: src.player"
& $python -m src.player @passedArgs
