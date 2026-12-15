"""Mescla aulas autorais (app/lessons_content/<lang>/<nn>.json) no app/lessons_seed.json.

Uso:
    .\\venv\\Scripts\\python.exe scripts\\build_content_seed.py --lang en --only 1-4
    .\\venv\\Scripts\\python.exe scripts\\build_content_seed.py --lang en
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import tutor_engine as engine  # noqa: E402


def parse_range(spec: str) -> set[int]:
    out: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Mescla aulas autorais no seed.")
    parser.add_argument("--lang", choices=["en", "es", "all"], default="all")
    parser.add_argument("--only", default="", help="Intervalos de order_index, ex.: 1-4 ou 1,3,5-8")
    parser.add_argument("--out", default=str(ROOT / "app" / "lessons_seed.json"))
    parser.add_argument("--content-dir", default=str(ROOT / "app" / "lessons_content"))
    args = parser.parse_args()

    out = Path(args.out)
    seed = {}
    if out.exists():
        try:
            seed = json.loads(out.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            seed = {}
    if not isinstance(seed, dict):
        seed = {}
    seed.setdefault("en", {})
    seed.setdefault("es", {})

    langs = ["en", "es"] if args.lang == "all" else [args.lang]
    only = parse_range(args.only) if args.only else None
    content_root = Path(args.content_dir)

    total = 0
    errors_total = 0
    for lang in langs:
        d = content_root / lang
        if not d.exists():
            continue
        for path in sorted(d.glob("*.json")):
            m = re.match(r"(\d+)\.json", path.name)
            if not m:
                continue
            idx = int(m.group(1))
            if only is not None and idx not in only:
                continue
            board = json.loads(path.read_text(encoding="utf-8"))
            errs = engine.validate_board(board, lang)
            if errs:
                errors_total += 1
                print(f"[{lang}#{idx}] INVALIDO: {errs}")
                continue
            board["source"] = "authored-v1"
            seed.setdefault(lang, {})[str(idx)] = board
            total += 1
            print(f"[{lang}#{idx}] OK: {board.get('title')}")

    out.write_text(json.dumps(seed, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Concluído. {total} aulas mescladas. Erros: {errors_total}")
    return 1 if errors_total else 0


if __name__ == "__main__":
    raise SystemExit(main())
