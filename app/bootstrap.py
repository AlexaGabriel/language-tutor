"""Composition root: monta serviços/adaptadores e os injeta na aplicação."""

from dataclasses import dataclass

from app.config import Settings, get_settings
from app.modules.flashcards.service import FlashcardService


@dataclass
class Container:
    settings: Settings
    flashcards: FlashcardService


def build_container(settings: Settings | None = None) -> Container:
    settings = settings or get_settings()
    return Container(
        settings=settings,
        flashcards=FlashcardService(),
    )
