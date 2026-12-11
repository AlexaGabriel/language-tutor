"""Relógio do sistema (funções puras de tempo para domínio/serviços)."""

from datetime import datetime


def now() -> datetime:
    return datetime.now()


def now_iso() -> str:
    return datetime.now().isoformat()
