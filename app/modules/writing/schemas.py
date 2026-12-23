"""Contratos do modo Escrita (tema sorteado -> texto do aluno -> feedback)."""

from pydantic import BaseModel, Field


class WritingPrompt(BaseModel):
    title: str = Field(description="Tema curto proposto, em português.")
    prompt_pt: str = Field(description="Instrução em português dizendo o que escrever e no idioma alvo.")
    min_words: int = Field(default=0, description="Quantidade mínima de palavras sugerida para o nível.")
    target_lang: str = Field(default="", description="Idioma em que o aluno deve escrever.")


class WritingCorrection(BaseModel):
    original: str = Field(description="Trecho do texto do aluno com problema.")
    suggestion: str = Field(description="Versão corrigida e natural do trecho, no idioma alvo.")
    explanation_pt: str = Field(description="Explicação curta em português do ajuste.")


class WritingEvaluation(BaseModel):
    corrected_text: str = Field(description="Versão revisada e natural do texto completo, no idioma alvo.")
    overall_feedback_pt: str = Field(description="Resumo em português de como o texto ficou e o que melhorar.")
    strengths: list[str] = Field(
        default_factory=list,
        description="Pontos fortes do texto, em português.",
    )
    corrections: list[WritingCorrection] = Field(
        default_factory=list,
        description="Ajustes concretos de gramática, vocabulário ou coesão.",
    )
    next_step_pt: str = Field(default="", description="Uma dica prática de próximo passo, em português.")
    grammar_topic: str = Field(
        default="",
        description="Tópico principal dos ajustes, ou vazio se não houver correções.",
    )
