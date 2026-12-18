"""Domínio puro de flashcards: entidade tipada + SRS (SM-2 simplificado)."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Flashcard:
    id: int
    language: str
    level: str
    term: str
    translation: str
    context_title: str = ""
    mastered_count: int = 0
    next_review_at: str | None = None
    interval_days: float = 0.0
    ease: float = 2.5
    reps: int = 0
    lapses: int = 0

    def edited(self, term: str, translation: str, context_title: str,
               level: str | None, *, now_iso: str) -> "Flashcard":
        """Nova versão após edição; mudar termo/tradução reinicia o SRS."""
        changed = (
            term.strip() != (self.term or "").strip()
            or translation.strip() != (self.translation or "").strip()
        )
        updated = replace(
            self,
            term=term.strip(),
            translation=translation.strip(),
            context_title=(context_title or "").strip(),
            level=level if level else self.level,
        )
        if changed:
            updated = replace(
                updated, mastered_count=0, interval_days=0.0, ease=2.5, reps=0,
                lapses=0, next_review_at=now_iso,
            )
        return updated

    def to_dict(self) -> dict:
        return {
            "id": self.id, "language": self.language, "level": self.level,
            "term": self.term, "translation": self.translation,
            "context_title": self.context_title,
            "mastered_count": self.mastered_count,
            "next_review_at": self.next_review_at,
            "interval_days": self.interval_days, "ease": self.ease,
            "reps": self.reps, "lapses": self.lapses,
        }


@dataclass(frozen=True)
class GradeResult:
    interval_days: float
    ease: float
    reps: int
    lapses_increment: int
    mastered_delta: int | None  # None = zerar; demais = somar ao contador
    due_at: datetime


def apply_grade(
    interval_days: float,
    ease: float,
    reps: int,
    grade: str,
    now: datetime,
) -> GradeResult:
    interval = float(interval_days or 0)
    ease_factor = float(ease or 2.5)
    repetitions = int(reps or 0)

    if grade == "again":
        return GradeResult(
            interval_days=0,
            ease=max(1.3, ease_factor - 0.2),
            reps=0,
            lapses_increment=1,
            mastered_delta=None,
            due_at=now + timedelta(minutes=10),
        )
    if grade == "hard":
        new_interval = max(1.0, round((interval or 1.0) * 1.2, 2))
        return GradeResult(
            interval_days=new_interval,
            ease=max(1.3, ease_factor - 0.05),
            reps=repetitions + 1,
            lapses_increment=0,
            mastered_delta=-1,
            due_at=now + timedelta(days=new_interval),
        )
    if grade == "good":
        new_interval = 1.0 if repetitions == 0 else max(1.0, round((interval or 1.0) * ease_factor, 2))
        return GradeResult(
            interval_days=new_interval,
            ease=min(3.0, ease_factor + 0.1),
            reps=repetitions + 1,
            lapses_increment=0,
            mastered_delta=1,
            due_at=now + timedelta(days=new_interval),
        )
    raise ValueError(f"grade inválido: {grade}")
