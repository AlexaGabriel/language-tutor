"""Sincroniza app/lessons_seed.json com a tabela lesson_boards do banco.

Uso:
    .\\venv\\Scripts\\python.exe scripts\\resync_lesson_boards.py [--force]

Por padrão preserva boards gerados por IA (source 'ai-pregenerated-v1');
use --force para sobrescrever tudo. Zera o progresso das aulas em andamento
que recebem um board novo, para evitar índices/respostas desalinhados.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import database as db  # noqa: E402
from app.config import get_settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Sincroniza lesson_boards com o seed.")
    parser.add_argument("--force", action="store_true", help="Sobrescreve também boards gerados por IA.")
    parser.add_argument("--keep-progress", action="store_true", help="Não zera o progresso das aulas em andamento.")
    args = parser.parse_args()

    settings = get_settings()
    db.DB_PATH = str(settings.db_path)
    db.init_db()

    seed = db.load_lessons_seed()
    if not seed:
        print("Seed vazio; nada a sincronizar.")
        return 1

    updated = 0
    skipped = 0
    reset = 0
    for lang, lessons in seed.items():
        if not isinstance(lessons, dict):
            continue
        modules = {int(m["order_index"]): m for m in db.get_curriculum(lang)["modules"]}
        for order_index, board in lessons.items():
            if not isinstance(board, dict):
                continue
            module = modules.get(int(order_index))
            if module is None:
                continue
            existing = db.get_lesson_board(module["id"])
            if existing and existing.get("source") == "ai-pregenerated-v1" and not args.force:
                skipped += 1
                continue
            db.save_lesson_board(module["id"], board)
            updated += 1
            if not args.keep_progress and module.get("status") == "in_progress":
                db.update_module_progress(
                    module["id"],
                    score=0,
                    mastered_concepts=[],
                    status="in_progress",
                    activity_index=0,
                    activity_results=[],
                )
                reset += 1

    print(
        f"Boards sincronizados: {updated} | ignorados (IA): {skipped} | "
        f"progresso reiniciado: {reset}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
