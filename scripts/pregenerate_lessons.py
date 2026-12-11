"""Pré-gera boards com o Ollama local UMA vez e grava em lessons_seed.json.

Uso (com o servidor parado e o modelo `meu-tutor` disponível):

    .\\venv\\Scripts\\python.exe scripts\\pregenerate_lessons.py --lang en --limit 4
    .\\venv\\Scripts\\python.exe scripts\\pregenerate_lessons.py            # todos

É resumível: módulos já presentes no arquivo de saída são pulados
(use --force para regerar). Cada board é validado com validate_board e
gerado em modo strict (allow_fallback=False): se a IA não produzir teoria/
exemplos válidos específicos do módulo, o item é reportado como falha em vez
de ser substituído silenciosamente pelos exemplos genéricos de fallback.
(As atividades podem ser derivadas deterministicamente dos exemplos da
teoria quando o modelo não devolve as 7 no formato pedido.)
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import tutor_engine as engine  # noqa: E402
from app import database  # noqa: E402


def load_existing(out: Path) -> dict:
    if out.exists():
        try:
            data = json.loads(out.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            pass
    return {"en": {}, "es": {}}


def main() -> int:
    parser = argparse.ArgumentParser(description="Pré-gera aulas com IA para o seed estático.")
    parser.add_argument("--lang", choices=["en", "es", "all"], default="all")
    parser.add_argument("--limit", type=int, default=0, help="Máx. de módulos tentados por idioma (0 = todos)")
    parser.add_argument("--out", default=str(ROOT / "app" / "lessons_seed.json"))
    parser.add_argument("--force", action="store_true", help="Regera mesmo os já presentes")
    args = parser.parse_args()

    database.init_db()
    out = Path(args.out)
    seed = load_existing(out)

    # Geração canônica: sem memória pessoal nem fraquezas do banco atual.
    engine.build_memory_context = lambda *a, **k: ""  # type: ignore[misc]
    engine.get_top_weaknesses = lambda *a, **k: []  # type: ignore[misc]

    langs = ["en", "es"] if args.lang == "all" else [args.lang]
    failures = []
    for lang in langs:
        modules = [
            m for m in database.get_curriculum(lang)["modules"]
            if m.get("module_type") != "remedial"
        ]
        modules.sort(key=lambda m: m["order_index"])
        attempted = 0
        for module in modules:
            key = str(module["order_index"])
            if not args.force and isinstance(seed.get(lang, {}).get(key), dict):
                continue
            if args.limit and attempted >= args.limit:
                break
            attempted += 1
            print(f"[{lang}#{key}] {module['title']} ...", flush=True)
            try:
                board = engine.generate_lesson_board(module, allow_fallback=False).model_dump()
            except Exception as error:  # noqa: BLE001 - reportar e seguir para o próximo
                failures.append((lang, key, str(error)))
                print(f"  FALHA: {error}")
                continue
            board["source"] = "ai-pregenerated-v1"
            seed.setdefault(lang, {})[key] = board
            out.write_text(json.dumps(seed, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"Concluído. Falhas: {len(failures)}")
    for lang, key, error in failures:
        print(f"  - {lang}#{key}: {error}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
