"""Cliente Ollama central: único ponto que chama o SDK (com retry de JSON)."""

import json

import ollama


class OllamaJsonClient:
    def __init__(self, model: str = "meu-tutor", host: str | None = None,
                 timeout_s: float | None = None, client=None):
        self.model = model
        self.timeout_s = timeout_s
        if client is not None:
            self._client = client
        elif host:
            try:
                self._client = ollama.Client(host=host, timeout=timeout_s)
            except TypeError:
                self._client = ollama.Client(host=host)
        else:
            self._client = None  # usa ollama.chat global

    def _chat(self, messages, schema, temperature):
        kwargs = {
            "model": self.model,
            "messages": messages,
            "format": schema,
            "think": False,
            "options": {"temperature": temperature},
        }
        if self._client is not None:
            return self._client.chat(**kwargs)
        return ollama.chat(**kwargs)

    def chat_json(self, messages: list[dict], schema: dict, temperature: float) -> dict:
        last_error = None
        current_messages = list(messages)
        for _ in range(2):
            response = self._chat(current_messages, schema, temperature)
            try:
                return json.loads(response.message.content)
            except (TypeError, ValueError) as error:
                last_error = error
                current_messages = current_messages + [
                    {"role": "assistant", "content": response.message.content},
                    {
                        "role": "user",
                        "content": "Your previous output was invalid JSON. Return ONLY valid JSON matching the schema.",
                    },
                ]
        raise ValueError("O modelo não retornou um JSON válido.") from last_error


def default_client():
    from app.config import get_settings

    settings = get_settings()
    return OllamaJsonClient(
        model=settings.ollama_model,
        host=settings.ollama_host,
        timeout_s=settings.ollama_timeout_s,
    )
