$ErrorActionPreference = "Stop"

$python = Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Virtuelle Umgebung nicht gefunden: $python"
}

$logPath = Join-Path $PSScriptRoot "last_headless_run.log"
$startedAt = Get-Date
@(
    "PlayerGrid headless verification"
    "Start: $startedAt"
    "Repository: $((Resolve-Path (Join-Path $PSScriptRoot '..')).Path)"
    ""
) | Set-Content -LiteralPath $logPath -Encoding UTF8

$oldPythonIoEncoding = $env:PYTHONIOENCODING
$env:PYTHONIOENCODING = "utf-8"

function Invoke-TestPhase {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][scriptblock]$Action,
        [Parameter(Mandatory = $true)][string]$SuccessMarker
    )

    $begin = "CHECKPOINT START: $Name"
    Write-Host $begin
    Add-Content -LiteralPath $logPath -Value $begin -Encoding UTF8

    $oldErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $output = & $Action 2>&1 | ForEach-Object {
            $_
            $_ | Out-File -LiteralPath $logPath -Append -Encoding utf8
        }
    }
    finally {
        $ErrorActionPreference = $oldErrorActionPreference
    }
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        $failure = "CHECKPOINT FAIL: $Name (exit code $exitCode)"
        Write-Host $failure
        Add-Content -LiteralPath $logPath -Value $failure -Encoding UTF8
        exit $exitCode
    }

    if (-not ($output -join "`n").Contains($SuccessMarker)) {
        $failure = "CHECKPOINT FAIL: $Name (missing marker: $SuccessMarker)"
        Write-Host $failure
        Add-Content -LiteralPath $logPath -Value $failure -Encoding UTF8
        exit 1
    }

    $success = "CHECKPOINT PASS: $Name"
    Write-Host $success
    Add-Content -LiteralPath $logPath -Value $success -Encoding UTF8
}

$tempRoot = Join-Path $env:TEMP ("PlayerGrid-tests-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $tempRoot | Out-Null
$oldTemp = $env:TEMP
$oldTmp = $env:TMP
try {
    $env:TEMP = $tempRoot
    $env:TMP = $tempRoot

    Invoke-TestPhase "pytest" {
        & $python -m pytest (Join-Path $PSScriptRoot ".") -v --basetemp (Join-Path $tempRoot "pytest") 2>&1
    } "passed"

    Invoke-TestPhase "Flet API" {
        & $python (Join-Path $PSScriptRoot "check_flet_api.py") 2>&1
    } "OK - alle verwendeten ft.*-Namen existieren"

    Invoke-TestPhase "PlayerGrid headless verification" {
        & $python (Join-Path $PSScriptRoot "verify_player_grid.py") 2>&1
    } "[RESULT] ALL PASS"

    Invoke-TestPhase "Roomcards Web UI / Playwright" {
        & $python (Join-Path $PSScriptRoot "verify_web_ui.py") 2>&1
    } "[RESULT] ALL PASS"

    $finish = "ALL HEADLESS CHECKS PASS"
    Write-Host $finish
    Add-Content -LiteralPath $logPath -Value $finish -Encoding UTF8
}
finally {
    $env:PYTHONIOENCODING = $oldPythonIoEncoding
    $env:TEMP = $oldTemp
    $env:TMP = $oldTmp
    if (Test-Path $tempRoot) {
        Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
