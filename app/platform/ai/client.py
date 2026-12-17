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


def ollama_status() -> dict:
    """Checagem leve do Ollama para /api/health (não carrega modelo)."""
    from app.config import get_settings

    settings = get_settings()
    target_model = settings.ollama_model
    try:
        if settings.ollama_host:
            client = ollama.Client(host=settings.ollama_host, timeout=5.0)
            response = client.list()
        else:
            response = ollama.list()
    except Exception as error:  # noqa: BLE001 - health check nunca derruba a rota
        return {
            "reachable": False,
            "model": target_model,
            "model_available": False,
            "error": str(error),
        }

    models = getattr(response, "models", None)
    if models is None and isinstance(response, dict):
        models = response.get("models", [])
    names: list[str] = []
    for item in models or []:
        name = getattr(item, "model", None)
        if name is None and isinstance(item, dict):
            name = item.get("model") or item.get("name")
        if name:
            names.append(str(name))
    available = any(
        name == target_model or name.startswith(f"{target_model}:") for name in names
    )
    return {
        "reachable": True,
        "model": target_model,
        "model_available": available,
    }
