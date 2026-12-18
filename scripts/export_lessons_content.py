"""Exporta app/lessons_seed.json para app/lessons_content/<lang>/NN.json.

Fonte da verdade: lessons_seed.json. Este script materializa as cópias por
idioma consumidas por scripts/build_content_seed.py (autoria). Depois de editar
o seed, rode este script para manter lessons_content alinhado.

Uso:
    python scripts/export_lessons_content.py --lang es
    python scripts/export_lessons_content.py --lang all
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "app" / "lessons_seed.json"
CONTENT = ROOT / "app" / "lessons_content"


def export_lang(lang: str, seed: dict, force: bool = False) -> int:
    entries = seed.get(lang, {})
    directory = CONTENT / lang
    directory.mkdir(parents=True, exist_ok=True)
    expected = {f"{int(idx):02d}.json" for idx in entries if int(idx) > 0}
    for stale in directory.glob("*.json"):
        if stale.name not in expected:
            stale.unlink()
    total = 0
    skipped = 0
    for idx, entry in entries.items():
        idx_int = int(idx)
        if idx_int <= 0:
            continue
        path = directory / f"{idx_int:02d}.json"
        if path.exists() and not force:
            try:
                current = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                current = {}
            if current.get("source") == "authored-v1":
                print(f"[{lang}#{idx_int}] preservado (authored-v1); use --force para sobrescrever")
                skipped += 1
                continue
        path.write_text(json.dumps(entry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        total += 1
    print(f"[{lang}] {total} aulas exportadas para {directory} ({skipped} preservadas)")
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description="Exporta o seed para lessons_content/<lang>/.")
    parser.add_argument("--lang", choices=["en", "es", "all"], default="all")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Sobrescreve também arquivos authored-v1 existentes.",
    )
    args = parser.parse_args()
    seed = json.loads(SEED.read_text(encoding="utf-8"))
    langs = ["en", "es"] if args.lang == "all" else [args.lang]
    for lang in langs:
        export_lang(lang, seed, force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())