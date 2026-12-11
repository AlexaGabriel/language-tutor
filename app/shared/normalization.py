"""Normalizações de texto puras (respostas de aula e termos de dicionário)."""

import re
import unicodedata


def normalize_answer(value: str) -> str:
    """Compara respostas ignorando acentos/caixa/pontuação — mas preserva ñ."""
    text = unicodedata.normalize(
        "NFKD", str(value or "").replace("ñ", "\ue000").replace("Ñ", "\ue000")
    )
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.replace("\ue000", "ñ").lower()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def normalize_term(value: str) -> str:
    text = unicodedata.normalize("NFC", str(value or "")).strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip(" \t\r\n\"'‘’“”«».,;:!?()[]{}")


def loose_term(value: str) -> str:
    text = str(value or "").replace("ñ", "\ue000").replace("Ñ", "\ue000")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.replace("\ue000", "ñ")
    return normalize_term(text)
