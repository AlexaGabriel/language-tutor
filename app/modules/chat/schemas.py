"""Contrato da resposta do tutor (conversa e avaliação de leitura)."""

from pydantic import BaseModel, Field


class TutorResponse(BaseModel):
    spoken_reply: str = Field(
        description="A resposta natural do tutor NO IDIOMA ALVO adaptada estritamente ao nível CEFR do aluno. Responda primeiro ao que o aluno disse; só termine com uma pergunta se ela continuar naturalmente o tópico atual."
    )
    has_error: bool = Field(
        description="True apenas se houver erro gramatical, de vocabulário ou portunhol relevante para o nível. False se a frase estiver natural."
    )
    corrected_sentence: str = Field(
        description="A frase do aluno reescrita de forma natural NO IDIOMA ALVO (vazio se has_error for False)."
    )
    explanation_pt: str = Field(
        description="Explicação curta e direta em PORTUGUÊS sobre o erro cometido (vazio se has_error for False)."
    )
    grammar_topic: str = Field(
        description="Categoria curta do erro (ex: 'Present Perfect', 'Falso Cognato', 'Prepositions') ou 'None'."
    )
