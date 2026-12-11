"""Contratos do Modo Professor (aulas)."""

from typing import Literal

from pydantic import BaseModel, Field


class LessonExample(BaseModel):
    target_sentence: str = Field(description="Frase de exemplo no idioma alvo.")
    portuguese_translation: str = Field(description="Tradução natural para o português.")
    usage_note: str = Field(description="Nota curta em português sobre quando ou como usar a frase.")


ActivityKind = Literal["multiple_choice", "fill_blank", "reorder", "listen", "translate"]
ActivityPhase = Literal["practice", "application", "review"]


class LessonActivity(BaseModel):
    kind: ActivityKind = Field(description="Tipo da atividade.")
    phase: ActivityPhase = Field(description="Fase pedagógica da atividade.")
    prompt: str = Field(description="Enunciado no idioma alvo. Para tradução, a frase em português.")
    instruction_pt: str = Field(description="Instrução curta em português sobre o que fazer.")
    options: list[str] = Field(default_factory=list, description="Opções (múltipla escolha) ou palavras embaralhadas (reordenar).")
    answer: str = Field(description="Resposta canônica. Nunca é enviada ao cliente antes da correção.")
    acceptable_answers: list[str] = Field(default_factory=list, description="Respostas alternativas aceitas.")
    hint_pt: str = Field(description="Dica curta em português.")
    explanation_pt: str = Field(description="Explicação curta em português da resposta correta.")
    success_criteria: str = Field(default="", description="Critério objetivo de acerto.")
    audio_text: str = Field(default="", description="Texto a ser sintetizado na atividade de escuta.")


class LessonTheory(BaseModel):
    title: str = Field(description="Título curto da aula no idioma alvo.")
    explanation_pt: str = Field(description="Explicação didática em português, máximo 3 parágrafos curtos.")
    examples: list[LessonExample] = Field(description="Exatamente 3 exemplos progressivos.")
    common_pitfall_pt: str = Field(description="Erro típico de brasileiros nesse tópico, em português.")


class LessonActivities(BaseModel):
    activities: list[LessonActivity] = Field(description="Atividades na ordem solicitada.")
    consolidation_prompt: str = Field(default="", description="Pergunta curta de reflexão no idioma alvo.")


class LessonBoard(BaseModel):
    title: str
    explanation_pt: str
    examples: list[LessonExample]
    common_pitfall_pt: str
    activities: list[LessonActivity]
    consolidation_prompt: str = ""


class LessonJudgeResult(BaseModel):
    equivalent: bool = False
    corrected_sentence: str = ""
    explanation_pt: str = ""
