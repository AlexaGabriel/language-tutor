"""Contratos do modo Tradução (texto do app -> versão do aluno -> correção)."""

from pydantic import BaseModel, Field


class TranslationExercise(BaseModel):
    title: str = Field(description="Título curto do texto proposto, no idioma da fonte.")
    source_text: str = Field(description="Texto curto (2 a 4 frases) para o aluno traduzir.")


class TranslationEvaluation(BaseModel):
    equivalent: bool = Field(
        default=False,
        description="True se a tradução do aluno preserva o sentido de forma natural e equivalente.",
    )
    corrected_translation: str = Field(
        description="Versão natural e correta da tradução, no idioma-alvo da resposta."
    )
    explanation_pt: str = Field(
        description="Explicação curta em português do que ajustar (ou de que está equivalente)."
    )
    grammar_topic: str = Field(
        default="",
        description="Tópico gramatical/vocabular principal do ajuste, ou vazio se equivalente.",
    )
