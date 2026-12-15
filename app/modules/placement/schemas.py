"""Contratos HTTP e do juiz de escrita do teste de nível."""

from pydantic import BaseModel, Field


class PlacementStartRequest(BaseModel):
    lang: str


class PlacementAnswerItem(BaseModel):
    id: str = Field(description="Id de uma pergunta sorteada em /api/placement/start.")
    answer: str = Field(default="", description="Alternativa escolhida (texto exato da opção).")


class PlacementSubmitRequest(BaseModel):
    lang: str
    attempt_id: int = Field(description="Id retornado por /api/placement/start.")
    answers: list[PlacementAnswerItem] = []
    writing_prompt_id: str = ""
    writing: str = Field(default="", description="Texto livre escrito pelo aluno (inglês).")


class PlacementAudioRequest(BaseModel):
    lang: str
    attempt_id: int = Field(description="Id retornado por /api/placement/start.")
    question_id: str = Field(description="Id de uma pergunta de escuta sorteada na tentativa.")


class PlacementWritingEvaluation(BaseModel):
    level: str = Field(
        description="Nível CEFR indicativo da escrita: um de A1, A2, B1, B2, C1."
    )
    task_score: int = Field(description="0 a 5: cumpre a tarefa proposta.")
    grammar_score: int = Field(description="0 a 5: amplitude e precisão gramatical para o nível.")
    vocabulary_score: int = Field(description="0 a 5: amplitude e precisão lexical.")
    coherence_score: int = Field(description="0 a 5: organização e conexão das ideias.")
    explanation_pt: str = Field(
        description="Uma ou duas frases em português resumindo o nível e o principal ajuste."
    )
    corrected_excerpt: str = Field(
        description="Reescrita curta e natural de um trecho do texto do aluno, no idioma-alvo."
    )
