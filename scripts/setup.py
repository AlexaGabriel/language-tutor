"""Configura o modelo do Ollama e as vozes do Piper para o meu-tutor.

Uso:
    .\\venv\\Scripts\\python.exe scripts\\setup.py
    .\\venv\\Scripts\\python.exe scripts\\setup.py --download-model
    .\\venv\\Scripts\\python.exe scripts\\setup.py --skip-model --skip-voices

O script valida o Ollama, baixa as vozes Piper que faltarem (via
``piper.download_voices``) e cria o modelo ``meu-tutor`` no Ollama a partir do
GGUF local. Com ``--download-model``, baixa antes o GGUF Q4_K_M (~2.7 GB) do
Hugging Face.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402

GGUF_LOCAL_NAME = "Qwen3.5-4B.Q4_K_M.gguf"
GGUF_REPO_ID = "unsloth/Qwen3.5-4B-GGUF"
GGUF_REPO_FILE = "Qwen3.5-4B-Q4_K_M.gguf"
VOICES = ("en_US-lessac-medium", "es_ES-davefx-medium")
DEFAULT_MODEL = "meu-tutor"


def _ollama_models() -> set[str]:
    result = subprocess.run(
        ["ollama", "list"], capture_output=True, text=True, check=True
    )
    names: set[str] = set()
    for line in result.stdout.splitlines()[1:]:
        parts = line.split()
        if parts:
            names.add(parts[0])
    return names


def _model_listed(name: str, names: set[str]) -> bool:
    return any(
        entry == name or entry == f"{name}:latest" or entry.startswith(f"{name}:")
        for entry in names
    )


def download_model(destination: Path) -> bool:
    if destination.exists():
        print(f"[modelo] GGUF ja existe: {destination.name}")
        return True
    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        print("[modelo] huggingface_hub nao instalado. Rode: pip install -U huggingface_hub")
        return False
    print(
        f"[modelo] Baixando {GGUF_REPO_ID}/{GGUF_REPO_FILE} (~2.7 GB) do Hugging Face..."
    )
    try:
        downloaded = Path(
            hf_hub_download(repo_id=GGUF_REPO_ID, filename=GGUF_REPO_FILE, local_dir=str(ROOT))
        )
    except Exception as error:  # noqa: BLE001 - falha de rede deve virar mensagem clara
        print(f"[modelo] Falha no download: {error}")
        return False
    if downloaded.resolve() != destination.resolve():
        if destination.exists():
            destination.unlink()
        downloaded.replace(destination)
    print(f"[modelo] GGUF salvo em {destination}")
    return destination.exists()


def ensure_model(settings, *, download: bool, skip: bool) -> bool:
    if skip:
        print("[modelo] Pulado (--skip-model).")
        return True
    model_name = settings.ollama_model
    if not shutil.which("ollama"):
        print("[modelo] Ollama nao encontrado no PATH. Instale em https://ollama.com e rode de novo.")
        return False
    try:
        names = _ollama_models()
    except Exception as error:  # noqa: BLE001
        print(f"[modelo] Nao foi possivel consultar o Ollama: {error}")
        return False
    if _model_listed(model_name, names):
        print(f"[modelo] Modelo '{model_name}' ja esta disponivel no Ollama.")
        return True
    if model_name != DEFAULT_MODEL:
        print(
            f"[modelo] '{model_name}' nao esta no Ollama. Rode: ollama pull {model_name}\n"
            "         ou use OLLAMA_MODEL=meu-tutor apos criar o modelo local."
        )
        return False
    gguf = ROOT / GGUF_LOCAL_NAME
    if not gguf.exists() and download:
        if not download_model(gguf):
            return False
    if not gguf.exists():
        print(f"[modelo] GGUF nao encontrado: {gguf.name}")
        print(
            f"         Baixe de https://huggingface.co/{GGUF_REPO_ID} "
            f"({GGUF_REPO_FILE}) e salve como {GGUF_LOCAL_NAME} na raiz."
        )
        print("         Ou rode este script com --download-model.")
        print("         Alternativa: use um modelo que ja tem no Ollama via OLLAMA_MODEL=<modelo>.")
        return False
    print(f"[modelo] Criando '{model_name}' no Ollama a partir de Modelfile...")
    result = subprocess.run(
        ["ollama", "create", model_name, "-f", str(ROOT / "Modelfile")],
        cwd=str(ROOT),
    )
    if result.returncode != 0:
        print(f"[modelo] Falha ao criar o modelo (codigo {result.returncode}).")
        return False
    print(f"[modelo] Modelo '{model_name}' criado.")
    return True


def ensure_voices(settings, *, skip: bool) -> bool:
    if skip:
        print("[vozes] Pulado (--skip-voices).")
        return True
    voices_dir = settings.voices_dir
    missing = [
        name
        for name in VOICES
        if not (voices_dir / f"{name}.onnx").exists()
        or not (voices_dir / f"{name}.onnx.json").exists()
    ]
    if not missing:
        print("[vozes] Vozes Piper en_US e es_ES ja estao instaladas.")
        return True
    voices_dir.mkdir(parents=True, exist_ok=True)
    print(f"[vozes] Baixando vozes Piper: {', '.join(missing)}...")
    command = [
        sys.executable,
        "-m",
        "piper.download_voices",
        *missing,
        "--download-dir",
        str(voices_dir),
    ]
    result = subprocess.run(command)
    if result.returncode != 0:
        print("[vozes] Falha ao baixar as vozes. Veja a secao de vozes no README.")
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Valida o Ollama, cria o modelo meu-tutor e baixa as vozes Piper."
    )
    parser.add_argument(
        "--download-model",
        action="store_true",
        help="Baixa o GGUF Q4_K_M (~2.7 GB) do Hugging Face se ainda nao existir.",
    )
    parser.add_argument("--skip-model", action="store_true", help="Nao mexe no modelo do Ollama.")
    parser.add_argument("--skip-voices", action="store_true", help="Nao baixa vozes Piper.")
    args = parser.parse_args()

    settings = get_settings()
    model_ok = ensure_model(settings, download=args.download_model, skip=args.skip_model)
    voices_ok = ensure_voices(settings, skip=args.skip_voices)
    if model_ok and voices_ok:
        print("Setup concluido. Inicie o servidor com run.ps1/run.bat ou uvicorn app.main:app.")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
