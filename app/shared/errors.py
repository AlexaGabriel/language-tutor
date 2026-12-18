"""Erros de domínio. Serviços levantam estes; a camada HTTP os traduz."""

from __future__ import annotations


class AppError(Exception):
    """Base de todos os erros de negócio."""


class NotFoundError(AppError):
    def __init__(self, resource: str, identifier=None):
        self.resource = resource
        self.identifier = identifier
        suffix = f" {identifier}" if identifier is not None else ""
        super().__init__(f"{resource} não encontrado(a).{suffix}")


class DuplicateFlashcardError(AppError):
    def __init__(self, term: str = ""):
        self.term = term
        super().__init__("Já existe um flashcard com esse termo neste idioma.")


class InvalidLessonStateError(AppError):
    def __init__(self, detail: str):
        super().__init__(detail)


class ValidationAppError(AppError):
    pass


class OllamaServiceError(AppError):
    """Ollama inalcançável, modelo ausente ou resposta inválida."""
