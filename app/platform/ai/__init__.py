"""Adaptador de IA local (Ollama)."""

from app.platform.ai.client import OllamaJsonClient, default_client

__all__ = ["OllamaJsonClient", "default_client"]
