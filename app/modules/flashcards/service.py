"""Serviço de aplicação de flashcards (regras de caso de uso, sem HTTP)."""

from app import database as db
from app.modules.flashcards.domain import apply_grade
from app.modules.flashcards.repository import (
    FlashcardRepositoryPort,
    SQLiteFlashcardRepository,
)
from app.shared.clock import now, now_iso
from app.shared.errors import (
    DuplicateFlashcardError,
    NotFoundError,
    ValidationAppError,
)

VALID_GRADES = {"again", "hard", "good"}


class FlashcardService:
    def __init__(self, repository: FlashcardRepositoryPort | None = None):
        self._repo = repository or SQLiteFlashcardRepository(lambda: db.DB_PATH)

    def create(self, lang, level, term, translation, context_title="") -> bool:
        if not str(term or "").strip() or not str(translation or "").strip():
            raise ValidationAppError("Termo e tradução são obrigatórios.")
        created = self._repo.create_if_absent(lang, level, term, translation, context_title)
        if not created:
            return False
        db.record_study_event(lang, "flashcard_created")
        return True

    def list(self, lang) -> list[dict]:
        return [card.to_dict() for card in self._repo.list_by_language(lang)]

    def update(self, card_id, term, translation, context_title="", level=None) -> dict:
        if not str(term or "").strip() or not str(translation or "").strip():
            raise ValidationAppError("Termo e tradução são obrigatórios.")
        existing = self._repo.get_by_id(card_id)
        if existing is None:
            raise NotFoundError("Flashcard", card_id)
        clash = self._repo.find_by_term(existing.language, term)
        if clash is not None and clash.id != card_id:
            raise DuplicateFlashcardError(term)
        edited = existing.edited(term, translation, context_title, level, now_iso=now_iso())
        return self._repo.update(edited).to_dict()

    def grade(self, card_id, grade) -> None:
        if grade not in VALID_GRADES:
            raise ValidationAppError("grade deve ser 'again', 'hard' ou 'good'")
        card = self._repo.get_by_id(card_id)
        if card is None:
            raise NotFoundError("Flashcard", card_id)
        result = apply_grade(card.interval_days, card.ease, card.reps, grade, now())
        if not self._repo.save_grade(card_id, result):
            raise NotFoundError("Flashcard", card_id)
        db.record_study_event(card.language, "flashcard_graded")

    def master(self, card_id) -> None:
        if not self._repo.increment_mastered(card_id):
            raise NotFoundError("Flashcard", card_id)

    def delete(self, card_id) -> None:
        if not self._repo.delete(card_id):
            raise NotFoundError("Flashcard", card_id)
