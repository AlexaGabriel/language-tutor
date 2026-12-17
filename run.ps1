$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root "venv\Scripts\python.exe"
$port = if ($env:PORT) { $env:PORT } else { "8010" }

Write-Host ""
Write-Host "  meu-tutor" -ForegroundColor Cyan
Write-Host "  Tutor de idiomas com IA local" -ForegroundColor DarkGray
Write-Host ""

if (-not (Test-Path $python)) {
    Write-Host "Ambiente virtual nao encontrado em 'venv'." -ForegroundColor Red
    Write-Host "Crie com: python -m venv venv" -ForegroundColor Yellow
    Write-Host "Depois:  .\venv\Scripts\python.exe -m pip install -r requirements.txt" -ForegroundColor Yellow
    exit 1
}

if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Host "Aviso: Ollama nao encontrado no PATH." -ForegroundColor Yellow
    Write-Host "Instale em https://ollama.com e rode: .\venv\Scripts\python.exe scripts\setup.py --download-model" -ForegroundColor Yellow
} else {
    $models = ollama list 2>$null
    if ($models -notmatch "meu-tutor") {
        Write-Host "Aviso: o modelo 'meu-tutor' nao foi encontrado no Ollama." -ForegroundColor Yellow
        Write-Host "Rode: .\venv\Scripts\python.exe scripts\setup.py" -ForegroundColor Yellow
    }
}

$missingVoices = @()
foreach ($voice in @("voices\en_US-lessac-medium.onnx", "voices\es_ES-davefx-medium.onnx")) {
    if (-not (Test-Path (Join-Path $root $voice))) {
        $missingVoices += $voice
    }
}
if ($missingVoices.Count -gt 0) {
    Write-Host "Aviso: vozes Piper ausentes (o app roda em modo texto sem elas):" -ForegroundColor Yellow
    $missingVoices | ForEach-Object { Write-Host "  - $_" -ForegroundColor Yellow }
    Write-Host "Para baixar: .\venv\Scripts\python.exe scripts\setup.py --skip-model" -ForegroundColor Yellow
}

$frontDir = Join-Path $root "front"
if ((Test-Path (Join-Path $frontDir "node_modules")) -and (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Host "Compilando front TypeScript (front/src -> static/js)..." -ForegroundColor Cyan
    Push-Location $frontDir
    npm run build
    $buildExit = $LASTEXITCODE
    Pop-Location
    if ($buildExit -ne 0) {
        Write-Host "Falha no build do front (codigo $buildExit). Rode 'npm run typecheck' em front\ para detalhes." -ForegroundColor Red
        exit $buildExit
    }
} else {
    Write-Host "Aviso: front/node_modules ausente — usando o JS ja compilado em static/js." -ForegroundColor Yellow
    Write-Host "Para recompilar apos editar front/src: npm install (em front\) e npm run build." -ForegroundColor Yellow
}

Write-Host "Iniciando servidor em http://127.0.0.1:$port" -ForegroundColor Green
Write-Host "Pressione Ctrl+C para parar." -ForegroundColor DarkGray
Write-Host ""

& $python -m uvicorn app.main:app --reload --host 127.0.0.1 --port $port
