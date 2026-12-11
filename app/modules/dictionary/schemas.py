"""Contrato do resultado de tradução via IA."""

from pydantic import BaseModel, Field


class TranslationResult(BaseModel):
    translation: str = Field(description="Tradução curta e direta para o português.")
