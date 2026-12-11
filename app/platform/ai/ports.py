"""Portas (interfaces) que o núcleo usa para falar com o mundo externo."""

from typing import Protocol


class JsonChatPort(Protocol):
    """LLM que responde JSON estruturado a partir de mensagens."""

    def chat_json(self, messages: list[dict], schema: dict, temperature: float) -> dict:
        ...


class SpeechToTextPort(Protocol):
    def transcribe(self, file_path: str, lang_code: str) -> str:
        ...


class TextToSpeechPort(Protocol):
    def synthesize(self, text: str, lang_code: str, speed_scale: float) -> str:
        ...
