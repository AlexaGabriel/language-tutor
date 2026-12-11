"""Contratos da extração de memórias."""

from pydantic import BaseModel, Field


class MemoryItem(BaseModel):
    category: str = Field(description="Categoria: fact, preference, goal, event ou topic.")
    content: str = Field(description="Fato curto e objetivo sobre o aluno, em português.")
    keywords: list[str] = Field(default_factory=list, description="2 a 6 palavras-chave para busca.")
    importance: int = Field(default=1, description="Importância de 1 a 5.")


class MemoryExtraction(BaseModel):
    updated_summary: str = Field(description="Resumo narrativo atualizado, em inglês, com no máximo 60 palavras.")
    items: list[MemoryItem] = Field(default_factory=list, description="Novos fatos ou fatos atualizados sobre o aluno.")
