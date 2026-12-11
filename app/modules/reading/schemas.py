"""Contratos do exercício de leitura."""

from pydantic import BaseModel, Field


class VocabularyItem(BaseModel):
    term: str = Field(description="A palavra ou expressão exatamente como aparece no texto no idioma alvo.")
    translation: str = Field(description="Tradução curta e direta para o português.")


class ReadingExercise(BaseModel):
    title: str
    text: str
    key_vocabulary: list[VocabularyItem] = Field(description="Lista de 3 expressões ou palavras-chave do texto.")
    comprehension_question: str
