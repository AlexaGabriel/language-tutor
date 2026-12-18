#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$ROOT/.venv/bin/python"
PORT="${PORT:-8010}"

echo ""
echo "  meu-tutor"
echo "  Tutor de idiomas com IA local"
echo ""

if [ ! -x "$PY" ]; then
  echo "Criando ambiente virtual .venv..." >&2
  python3 -m venv "$ROOT/.venv"
  "$PY" -m pip install --upgrade pip
  "$PY" -m pip install -r "$ROOT/requirements.txt"
  "$PY" -m pip install -r "$ROOT/requirements-cuda.txt" || \
    echo "[AVISO] requirements-cuda.txt não instalado (sem CUDA?). Seguindo em CPU." >&2
fi

if ! command -v ollama >/dev/null 2>&1; then
  echo "[AVISO] Ollama não encontrado no PATH." >&2
  echo "Instale em https://ollama.com e rode: .venv/bin/python scripts/setup.py --download-model" >&2
else
  if ! ollama list 2>/dev/null | grep -q "meu-tutor"; then
    echo "[AVISO] o modelo 'meu-tutor' não foi encontrado no Ollama." >&2
    echo "Rode: .venv/bin/python scripts/setup.py" >&2
  fi
fi

MISSING_VOICES=0
for voice in "voices/en_US-lessac-medium.onnx" "voices/es_ES-davefx-medium.onnx"; do
  if [ ! -f "$ROOT/$voice" ]; then
    echo "[AVISO] voz Piper ausente: $voice (o app roda em modo texto sem elas):" >&2
    MISSING_VOICES=1
  fi
done
if [ "$MISSING_VOICES" -eq 1 ]; then
  echo "Para baixar: .venv/bin/python scripts/setup.py --skip-model" >&2
fi

if [ -d "$ROOT/front/node_modules" ] && command -v npm >/dev/null 2>&1; then
  echo "Compilando front TypeScript (front/src -> static/js)..." >&2
  ( cd "$ROOT/front" && npm run build ) || { echo "Falha no build do front." >&2; exit 1; }
else
  echo "[AVISO] front/node_modules ausente — usando o JS já compilado em static/js." >&2
fi

echo "Iniciando servidor em http://127.0.0.1:$PORT" >&2
echo "Pressione Ctrl+C para parar." >&2
echo ""

exec "$PY" -m uvicorn app.main:app --reload --host 127.0.0.1 --port "$PORT"