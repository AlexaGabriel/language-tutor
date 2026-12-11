"""Constroi data/dictionary.db (EN/ES -> pt) a partir de extrações do Wiktionary.

Fontes (Kaikki/Wiktextract, JSONL ou JSONL.gz):
- Inglês: https://kaikki.org/dictionary/rawdata.html (enwiktionary)
- Espanhol: https://kaikki.org/eswiktionary/rawdata.html (eswiktionary)

Exemplo:

    .\\venv\\Scripts\\python.exe scripts\\build_dictionary.py `
        --input-en C:\\dados\\enwiktionary.jsonl.gz `
        --input-es C:\\dados\\eswiktionary.jsonl.gz

O download bruto é grande; o script filtra em streaming apenas entradas
EN/ES com tradução para português e gera um SQLite enxuto, consultado em
milissegundos por app/dictionary.py. O arquivo data/dictionary.db não deve
ir para o git (ver .gitignore) e pode ser reconstruído com este comando.
Licença da fonte: CC BY-SA (Wiktionary) — manter atribuição ao redistribuir.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.dictionary import build_dictionary_db  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Constroi o dicionário offline EN/ES -> pt.")
    parser.add_argument("--input-en", default="", help="JSONL/JSONL.gz da edição em inglês do Wiktionary")
    parser.add_argument("--input-es", default="", help="JSONL/JSONL.gz da edição em espanhol do Wiktionary")
    parser.add_argument("--out", default=str(ROOT / "data" / "dictionary.db"))
    args = parser.parse_args()
    inputs = [p for p in (args.input_en, args.input_es) if p]
    if not inputs:
        parser.error("Informe ao menos --input-en ou --input-es.")
    result = build_dictionary_db(inputs, args.out)
    print(f"OK: {result['entries']} entradas em {result['path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
