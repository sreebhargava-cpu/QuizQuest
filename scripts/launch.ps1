$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $projectRoot
try {
    $pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $pythonPath)) {
        py -3.14 -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.14 (64-bit), then run this launcher again.' }
        & $pythonPath -m pip install -e .
        if ($LASTEXITCODE -ne 0) { throw 'Could not install QuizQuest dependencies.' }
    }
    & $pythonPath -m desktop.main
    if ($LASTEXITCODE -ne 0) { throw 'QuizQuest exited with an error. See the local QuizQuest log.' }
}
finally { Pop-Location }
