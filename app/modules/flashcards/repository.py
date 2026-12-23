"""Repositório de flashcards: porta (domínio) + adaptador SQLite."""

from typing import Callable, Protocol

from app.modules.flashcards.domain import Flashcard, GradeResult
from app.platform.db import unit_of_work
from app.platform.db.connection import connect
from app.shared.clock import now_iso
from app.shared.normalization import loose_term

_COLUMNS = (
    "id, language, level, term, translation, context_title, mastered_count, "
    "next_review_at, interval_days, ease, reps, lapses"
)


def _to_flashcard(row) -> Flashcard:
    return Flashcard(
        id=row["id"], language=row["language"], level=row["level"],
        term=row["term"], translation=row["translation"],
        context_title=row["context_title"] or "",
        mastered_count=row["mastered_count"] or 0,
        next_review_at=row["next_review_at"],
        interval_days=float(row["interval_days"] or 0),
        ease=float(row["ease"] or 2.5),
        reps=int(row["reps"] or 0),
        lapses=int(row["lapses"] or 0),
    )


class FlashcardRepositoryPort(Protocol):
    def create_if_absent(self, lang, level, term, translation, context_title="") -> bool: ...
    def list_by_language(self, lang) -> list[Flashcard]: ...
    def get_by_id(self, card_id) -> Flashcard | None: ...
    def find_by_term(self, lang, term) -> Flashcard | None: ...
    def update(self, card: Flashcard) -> Flashcard: ...
    def save_grade(self, card_id, result: GradeResult) -> bool: ...
    def increment_mastered(self, card_id) -> bool: ...
    def delete(self, card_id) -> bool: ...


class SQLiteFlashcardRepository:
    def __init__(self, db_path_provider: Callable[[], str]):
        self._path = db_path_provider

    def create_if_absent(self, lang, level, term, translation, context_title="") -> bool:
        clean_term = str(term or "").strip()
        if not clean_term:
            return False
        target = loose_term(clean_term)
        with unit_of_work(self._path) as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                "SELECT id, term FROM flashcards WHERE language = ?", (lang,)
            ).fetchall()
            if any(loose_term(row["term"]) == target for row in existing):
                return False
            stamp = now_iso()
            conn.execute(
                """INSERT INTO flashcards
                   (timestamp, language, level, term, translation, context_title, mastered_count, next_review_at)
                   VALUES (?, ?, ?, ?, ?, ?, 0, ?)""",
                (stamp, lang, level, clean_term, str(translation or "").strip(),
                 str(context_title or "").strip(), stamp),
            )
            return True

    def list_by_language(self, lang) -> list[Flashcard]:
        conn = connect(self._path())
        try:
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM flashcards WHERE language = ? "
                "ORDER BY mastered_count ASC, id DESC",
                (lang,),
            ).fetchall()
        finally:
            conn.close()
        return [_to_flashcard(row) for row in rows]

    def get_by_id(self, card_id) -> Flashcard | None:
        conn = connect(self._path())
        try:
            row = conn.execute(
                f"SELECT {_COLUMNS} FROM flashcards WHERE id = ?", (card_id,)
            ).fetchone()
        finally:
            conn.close()
        return _to_flashcard(row) if row else None

    def find_by_term(self, lang, term) -> Flashcard | None:
        clean = str(term or "").strip()
        if not clean:
            return None
        conn = connect(self._path())
        try:
            row = conn.execute(
                f"SELECT {_COLUMNS} FROM flashcards WHERE language = ? AND LOWER(term) = LOWER(?) ORDER BY id LIMIT 1",
                (lang, clean),
            ).fetchone()
            if row:
                return _to_flashcard(row)
            target = loose_term(clean)
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM flashcards WHERE language = ?", (lang,)
            ).fetchall()
        finally:
            conn.close()
        for candidate in rows:
            if loose_term(candidate["term"]) == target:
                return _to_flashcard(candidate)
        return None

    def update(self, card: Flashcard) -> Flashcard:
        with unit_of_work(self._path) as conn:
            conn.execute(
                """UPDATE flashcards SET term = ?, translation = ?, context_title = ?,
                   level = ?, mastered_count = ?, interval_days = ?, ease = ?,
                   reps = ?, lapses = ?, next_review_at = ? WHERE id = ?""",
                (card.term, card.translation, card.context_title, card.level,
                 card.mastered_count, card.interval_days, card.ease, card.reps,
                 card.lapses, card.next_review_at, card.id),
            )
        updated = self.get_by_id(card.id)
        assert updated is not None
        return updated

    def save_grade(self, card_id, result: GradeResult) -> bool:
        if result.mastered_delta is None:
            mastered_sql = "mastered_count = 0"
        elif result.mastered_delta < 0:
            mastered_sql = "mastered_count = MAX(0, mastered_count - 1)"
        else:
            mastered_sql = "mastered_count = mastered_count + 1"
        with unit_of_work(self._path) as conn:
            cursor = conn.execute(
                f"""UPDATE flashcards SET {mastered_sql}, interval_days = ?, ease = ?,
                   reps = ?, lapses = lapses + ?, next_review_at = ? WHERE id = ?""",
                (result.interval_days, result.ease, result.reps,
                 result.lapses_increment, result.due_at.isoformat(), card_id),
            )
            return cursor.rowcount > 0

    def increment_mastered(self, card_id) -> bool:
        with unit_of_work(self._path) as conn:
            cursor = conn.execute(
                "UPDATE flashcards SET mastered_count = mastered_count + 1 WHERE id = ?",
                (card_id,),
            )
            return cursor.rowcount > 0

    def delete(self, card_id) -> bool:
        with unit_of_work(self._path) as conn:
            cursor = conn.execute("DELETE FROM flashcards WHERE id = ?", (card_id,))
            return cursor.rowcount > 0
