"""Dicionário offline em camadas para pt-BR (EN/ES -> português).

Ordem de busca (tudo local):
1. flashcard pessoal do usuário
2. cache persistente de traduções (SQLite principal)
3. dicionário local ``data/dictionary.db`` (build via scripts/build_dictionary.py)
4. Argos Translate offline, apenas para textos/frases e somente se instalado

Se nada resolver, quem chama (tutor_engine) cai para o Ollama e persiste o
resultado no cache com ``source='llm'``.
"""

import gzip
import hashlib
import json
import os
import re
import sqlite3
import tempfile
import unicodedata
from pathlib import Path

from app import database
from app.shared.normalization import loose_term, normalize_term  # noqa: F401  (re-export)

from app.config import get_settings


def context_hash(context: str) -> str:
    clean = loose_term(context or "")
    if not clean:
        return ""
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:16]


def lookup_personal(lang: str, term: str) -> str | None:
    if not normalize_term(term):
        return None
    from app.modules.flashcards.repository import SQLiteFlashcardRepository

    repo = SQLiteFlashcardRepository(lambda: database.DB_PATH)
    card = repo.find_by_term(lang, term)
    if card is None:
        return None
    translation = str(card.translation or "").strip()
    return translation or None


def lookup_cache(lang: str, term: str, context: str = "") -> str | None:
    norm = normalize_term(term)
    if not norm:
        return None
    return database.get_cached_translation(lang, norm, context_hash(context))


def store_cache(lang: str, term: str, translation: str, source: str, context: str = "") -> None:
    database.set_cached_translation(
        lang, normalize_term(term), translation, source=source, context_hash=context_hash(context)
    )


def lookup_dictionary_db(lang: str, term: str, db_path: Path | None = None) -> dict | None:
    path = Path(db_path) if db_path else get_settings().dictionary_db
    if not path.exists():
        return None
    exact = normalize_term(term)
    loose = loose_term(term)
    if not exact:
        return None
    rows = []
    conn = None
    try:
        conn = sqlite3.connect(str(path))
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT translation, headword, pos, gloss FROM entries WHERE lang = ? AND term_norm = ? ORDER BY id",
            (lang, exact),
        ).fetchall()
        if not rows:
            rows = conn.execute(
                "SELECT translation, headword, pos, gloss FROM entries WHERE lang = ? AND term_loose = ? ORDER BY id",
                (lang, loose),
            ).fetchall()
    except sqlite3.Error:
        return None
    finally:
        if conn is not None:
            conn.close()
    if not rows:
        return None
    translations = []
    for row in rows:
        text = str(row["translation"] or "").strip()
        if text and text not in translations:
            translations.append(text)
    if not translations:
        return None
    return {
        "translation": translations[0],
        "alternatives": translations,
        "source": "dictionary",
    }


def translate_argos(lang: str, text: str) -> str | None:
    """Tradução offline opcional (Argos). Retorna None se não instalado/configurado."""
    clean = str(text or "").strip()
    if not clean:
        return None
    try:
        from argostranslate import translate as argos_translate  # type: ignore

        target = "pb" if lang == "en" else "pt"
        result = argos_translate.translate(clean, lang, target)
        result = str(result or "").strip()
        return result or None
    except Exception:
        try:
            from argostranslate import translate as argos_translate  # type: ignore

            result = argos_translate.translate(clean, lang, "pt")
            result = str(result or "").strip()
            return result or None
        except Exception:
            return None


def translate_offline(lang: str, term: str, context: str = "", mode: str = "term") -> dict | None:
    """Resolve sem LLM. Retorna {'translation', 'alternatives', 'source'} ou None."""
    personal = lookup_personal(lang, term)
    if personal:
        return {"translation": personal, "alternatives": [personal], "source": "personal"}
    cached = lookup_cache(lang, term, context)
    if cached:
        return {"translation": cached, "alternatives": [cached], "source": "cache"}
    found = lookup_dictionary_db(lang, term)
    if found:
        return found
    if mode == "text":
        argos = translate_argos(lang, term)
        if argos:
            return {"translation": argos, "alternatives": [argos], "source": "argos"}
    return None


def _translations_from(obj: dict) -> list[dict]:
    found = []
    for item in obj.get("translations") or []:
        if isinstance(item, dict):
            found.append(item)
    for sense in obj.get("senses") or []:
        if isinstance(sense, dict):
            for item in sense.get("translations") or []:
                if isinstance(item, dict):
                    found.append(item)
    return found


def _is_portuguese(code) -> bool:
    return str(code or "").strip().lower() in {"pt", "pb", "pt-br", "portuguese", "língua portuguesa"}


def _open_text(path: Path):
    if str(path).endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", errors="ignore")
    return path.open("r", encoding="utf-8", errors="ignore")


def build_dictionary_db(input_paths, out_path) -> dict:
    """Constroi dictionary.db de forma atômica a partir de JSONL/JSONL.gz."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{out.name}.", suffix=".tmp", dir=str(out.parent))
    os.close(fd)
    tmp = Path(tmp_name)
    conn = None
    inserted = 0
    try:
        conn = sqlite3.connect(str(tmp))
        conn.execute(
            """CREATE TABLE entries (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   lang TEXT NOT NULL,
                   term_norm TEXT NOT NULL,
                   term_loose TEXT NOT NULL,
                   headword TEXT NOT NULL,
                   pos TEXT DEFAULT '',
                   translation TEXT NOT NULL,
                   gloss TEXT DEFAULT ''
               )"""
        )
        conn.execute("CREATE INDEX idx_entries_norm ON entries(lang, term_norm)")
        conn.execute("CREATE INDEX idx_entries_loose ON entries(lang, term_loose)")
        seen: set[tuple] = set()
        for raw_path in input_paths:
            path = Path(raw_path)
            with _open_text(path) as handle:
                for line in handle:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entry = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(entry, dict):
                        continue
                    lang = str(entry.get("lang_code") or entry.get("lang") or "").strip().lower()
                    if lang not in {"en", "es"}:
                        continue
                    headword = str(entry.get("word") or "").strip()
                    if not headword:
                        continue
                    pos = str(entry.get("pos") or "")
                    gloss = ""
                    for sense in entry.get("senses") or []:
                        if isinstance(sense, dict) and sense.get("glosses"):
                            gloss = str(sense["glosses"][0])
                            break
                    forms = []
                    for form in entry.get("forms") or []:
                        if isinstance(form, dict):
                            form_word = str(form.get("word") or form.get("text") or "").strip()
                            if form_word:
                                forms.append(form_word)
                    for translation_obj in _translations_from(entry):
                        if not _is_portuguese(translation_obj.get("lang_code") or translation_obj.get("code")):
                            continue
                        translation = str(
                            translation_obj.get("word") or translation_obj.get("text") or ""
                        ).strip()
                        if not translation:
                            continue
                        for term in [headword, *forms]:
                            key = (lang, normalize_term(term), translation.casefold())
                            if key in seen:
                                continue
                            seen.add(key)
                            conn.execute(
                                "INSERT INTO entries (lang, term_norm, term_loose, headword, pos, translation, gloss) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                (lang, normalize_term(term), loose_term(term), headword, pos, translation, gloss),
                            )
                            inserted += 1
                    if inserted and inserted % 5000 == 0:
                        conn.commit()
        conn.commit()
        conn.close()
        conn = None
        os.replace(tmp, out)
    finally:
        if conn is not None:
            conn.close()
        tmp.unlink(missing_ok=True)
    return {"entries": inserted, "path": str(out)}
