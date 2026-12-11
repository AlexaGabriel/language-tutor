@echo off
setlocal EnableExtensions

set "ROOT=%~dp0"
set "PYTHON=%ROOT%venv\Scripts\python.exe"
if not defined PORT set "PORT=8010"

title meu-tutor
echo.
echo   meu-tutor
echo   Tutor de idiomas com IA local
echo.

if not exist "%PYTHON%" (
    echo [ERRO] Ambiente virtual nao encontrado em "venv".
    echo Crie com: python -m venv venv
    echo Depois:    venv\Scripts\python.exe -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

where ollama >nul 2>&1
if errorlevel 1 (
    echo [AVISO] Ollama nao encontrado no PATH.
    echo Instale em https://ollama.com e rode: ollama create meu-tutor -f Modelfile
) else (
    ollama list 2>nul | findstr /i "meu-tutor" >nul
    if errorlevel 1 (
        echo [AVISO] O modelo "meu-tutor" nao foi encontrado no Ollama.
        echo Rode: ollama create meu-tutor -f Modelfile
    )
)

set "MISSING="
if not exist "%ROOT%voices\en_US-lessac-medium.onnx" set "MISSING=1"
if not exist "%ROOT%voices\es_ES-davefx-medium.onnx" set "MISSING=1"
if defined MISSING (
    echo [AVISO] Vozes Piper ausentes. Veja a secao "Vozes" no README para baixar.
)

echo Iniciando servidor em http://127.0.0.1:%PORT%
echo Pressione Ctrl+C para parar.
echo.

start "" "http://127.0.0.1:%PORT%"

"%PYTHON%" -m uvicorn app.main:app --reload --host 127.0.0.1 --port %PORT%

echo.
echo Servidor encerrado.
pause
endlocal
