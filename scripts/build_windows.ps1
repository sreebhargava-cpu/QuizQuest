$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $projectRoot
try {
    $pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Create .venv and install .[dev] first; see README.md.' }
    & $pythonPath -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'Tests failed; packaging stopped.' }
    # Other installed tools may supply an incompatible unversioned icuuc.dll.
    # Qt on Windows uses the OS ICU library; keep unrelated PATH DLLs out of discovery.
    $originalBuildPath = $env:PATH
    try {
        $pythonBase = & $pythonPath -c 'import sys; print(sys.base_prefix)'
        $env:PATH = @((Split-Path -Parent $pythonPath), $pythonBase, (Join-Path $pythonBase 'DLLs'), (Join-Path $env:WINDIR 'System32'), $env:WINDIR) -join ';'
        & $pythonPath -m PyInstaller --noconfirm --windowed --onedir --name QuizQuest --collect-data quizquest --exclude-module backend --exclude-module pytest --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick desktop/main.py
        if ($LASTEXITCODE -ne 0) { throw 'Windows packaging failed.' }
    }
    finally { $env:PATH = $originalBuildPath }
    Copy-Item -LiteralPath LICENSE -Destination dist/QuizQuest/LICENSE.txt
    Copy-Item -LiteralPath README.md -Destination dist/QuizQuest/README.md
    & $pythonPath scripts/third_party_notices.py
    if ($LASTEXITCODE -ne 0) { throw 'Could not gather third-party notices.' }
    & $pythonPath scripts/smoke_packaged.py dist/QuizQuest/QuizQuest.exe
    if ($LASTEXITCODE -ne 0) { throw 'The packaged application did not pass its startup check.' }
    Write-Host 'Portable application ready: dist/QuizQuest/QuizQuest.exe'
}
finally { Pop-Location }
