"""Serviço de aplicação de aulas: persiste estado usando o domínio puro.

As funções de persistência são injetadas (portas), então o serviço pode ser
testado com fakes sem SQLite.
"""

from app.modules.lessons.domain import (
    compute_score,
    is_lesson_complete,
    mastered_from_results,
    xp_award,
)


def persist_lesson_state(module, board, results, activity_index, *,
                         update_progress, unlock_next, add_xp, get_xp):
    total = len(board.get("activities") or [])
    score = compute_score(results, total)
    completed = is_lesson_complete(results, total)
    status = "completed" if completed else "in_progress"
    xp_total_module, xp_earned = xp_award(score, completed, module.get("xp_awarded"))
    next_index = total if completed else max(0, min(int(activity_index), max(total - 1, 0)))
    updated = update_progress(
        module["id"],
        score=score,
        mastered_concepts=mastered_from_results(results),
        status=status,
        xp_awarded=xp_total_module,
        activity_index=next_index,
        activity_results=results,
    )
    next_module = unlock_next(module["id"]) if completed else None
    xp_total = add_xp(module["language"], xp_earned) if xp_earned else get_xp(module["language"])["xp"]
    return {
        "module": updated,
        "completed": completed,
        "xp_earned": xp_earned,
        "xp_total": xp_total,
        "next_module": next_module,
    }
