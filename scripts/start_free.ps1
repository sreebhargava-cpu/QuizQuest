param([switch]$SetupOnly, [switch]$Hybrid, [ValidateRange(1024,65535)][int]$BackendPort=8000)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $projectRoot
try {
    $pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $pythonPath)) {
        py -3.14 -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.14 (64-bit), then run this script again.' }
        & $pythonPath -m pip install -e .
        if ($LASTEXITCODE -ne 0) { throw 'Could not install QuizQuest dependencies.' }
    }
    & $pythonPath scripts/setup_ollama.py
    if ($LASTEXITCODE -ne 0) { throw 'The local Ollama setup did not complete.' }
    $dataRoot = Join-Path $env:LOCALAPPDATA 'QuizQuest'
    $ollamaPath = Join-Path $dataRoot 'ollama\ollama.exe'
    # Isolate this runtime from any other Ollama installation and disable cloud features.
    $env:OLLAMA_HOST = '127.0.0.1:11435'
    $env:OLLAMA_MODELS = Join-Path $dataRoot 'models'
    $env:OLLAMA_NO_CLOUD = '1'
    $env:OLLAMA_MODEL = 'qwen3:4b'
    $env:OLLAMA_VALIDATOR_MODEL = 'qwen3:4b'
    $env:OLLAMA_EMBEDDING_MODEL = 'nomic-embed-text'
    $env:OLLAMA_BASE_URL = 'http://127.0.0.1:11435'
    $providerMode = if ($Hybrid) { 'hybrid' } else { 'ollama' }
    $env:QUIZQUEST_AI_PROVIDER = $providerMode
    $env:QUIZQUEST_BATCH_SIZE = '5'
    $env:QUIZQUEST_DAILY_BATCH_LIMIT = '0'
    $ollamaReady = $false
    try { $null = Invoke-RestMethod -Uri "$env:OLLAMA_BASE_URL/api/version" -TimeoutSec 2; $ollamaReady = $true } catch {}
    if (-not $ollamaReady) {
        Start-Process -FilePath $ollamaPath -ArgumentList 'serve' -WindowStyle Hidden -RedirectStandardOutput (Join-Path $dataRoot 'ollama.stdout.log') -RedirectStandardError (Join-Path $dataRoot 'ollama.stderr.log') | Out-Null
        for ($attempt = 0; $attempt -lt 30; $attempt++) {
            try { $null = Invoke-RestMethod -Uri "$env:OLLAMA_BASE_URL/api/version" -TimeoutSec 2; $ollamaReady = $true; break } catch { Start-Sleep -Seconds 1 }
        }
    }
    if (-not $ollamaReady) { throw 'The free local AI server could not start. See the QuizQuest Ollama logs.' }
    $installedModels = (Invoke-RestMethod -Uri "$env:OLLAMA_BASE_URL/api/tags" -TimeoutSec 5).models.name
    foreach ($modelName in @('qwen3:4b','nomic-embed-text')) {
        if ($installedModels -notcontains $modelName -and $installedModels -notcontains ($modelName + ':latest')) {
            Write-Host "Downloading free local model: $modelName"
            & $ollamaPath pull $modelName
            if ($LASTEXITCODE -ne 0) { throw "The model download did not complete: $modelName" }
        }
    }
    if ($SetupOnly) { Write-Host 'Free local AI setup is ready.'; return }
    $backendUrl = "http://127.0.0.1:$BackendPort"
    $backendReady = $false
    try {
        $backendHealth = Invoke-RestMethod -Uri "$backendUrl/health" -TimeoutSec 2
        if ($backendHealth.ai_provider -ne $providerMode) { throw "Another backend is already using port $BackendPort. Choose a different -BackendPort or stop it first." }
        $backendReady = $true
    } catch {
        if ($_.Exception.Message -like 'Another backend*') { throw }
    }
    if (-not $backendReady) {
        Start-Process -FilePath $pythonPath -ArgumentList '-m','uvicorn','backend.main:app','--host','127.0.0.1','--port',"$BackendPort" -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $dataRoot "backend-$BackendPort.stdout.log") -RedirectStandardError (Join-Path $dataRoot "backend-$BackendPort.stderr.log") | Out-Null
        for ($attempt = 0; $attempt -lt 30; $attempt++) {
            try {
                $backendHealth = Invoke-RestMethod -Uri "$backendUrl/health" -TimeoutSec 2
                if ($backendHealth.ai_provider -eq $providerMode) { $backendReady = $true; break }
            } catch {}
            Start-Sleep -Seconds 1
        }
    }
    if (-not $backendReady) { throw 'The local QuizQuest backend could not start. See the backend logs in local QuizQuest data.' }
    & $pythonPath -c "from quizquest.database import Database; from quizquest.engine import GameEngine; e=GameEngine(Database()); e.set_setting('backend_url','$backendUrl'); e.set_setting('ai_enabled',True)"
    & $pythonPath -m desktop.main
}
finally { Pop-Location }
