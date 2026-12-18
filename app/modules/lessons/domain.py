"""Domínio puro de aulas: regras sem HTTP, sem SQL, sem IA."""

from app.shared.normalization import normalize_answer


def evaluate_activity(activity: dict, user_answer: str) -> bool:
    kind = activity.get("kind")
    expected = activity.get("answer", "")
    answer_norm = normalize_answer(user_answer)
    if kind == "reorder":
        return answer_norm.split() == normalize_answer(expected).split()
    if kind == "multiple_choice":
        return answer_norm == normalize_answer(expected)
    accepted = [expected] + list(activity.get("acceptable_answers") or [])
    return any(answer_norm == normalize_answer(item) for item in accepted if str(item).strip())


def activity_feedback(lang_code: str, correct: bool, answer: str) -> str:
    if lang_code == "en":
        return "Correct! Well done." if correct else f"Not quite. The correct answer is: {answer}"
    return "¡Correcto! Muy bien." if correct else f"Casi. La respuesta correcta es: {answer}"


def results_map(results: list[dict]) -> dict[int, dict]:
    mapping = {}
    for item in results or []:
        if not isinstance(item, dict):
            continue
        try:
            mapping[int(item.get("index"))] = item
        except (TypeError, ValueError):
            continue
    return mapping


def compute_score(results: list[dict], total: int) -> int:
    if total <= 0:
        return 0
    correct = sum(1 for item in results if item.get("status") == "correct")
    return max(0, min(100, round(100 * correct / total)))


def is_lesson_complete(results: list[dict], total: int) -> bool:
    if total <= 0:
        return False
    answered = {
        int(item.get("index"))
        for item in results
        if isinstance(item, dict) and item.get("status") in ("correct", "revealed", "wrong")
    }
    return all(index in answered for index in range(total))


def mastered_from_results(results: list[dict]) -> list[str]:
    return [
        f"activity_{int(item.get('index')) + 1}"
        for item in results
        if item.get("status") == "correct"
    ]


def record_result(results: list[dict], index: int, status: str, answer: str) -> list[dict]:
    """Registra resultado sem apagar um acerto/revelação com um erro posterior."""
    updated = [dict(item) for item in results if isinstance(item, dict)]
    entry = results_map(updated).get(index)
    if entry is None:
        entry = {"index": index}
        updated.append(entry)
    if entry.get("status") in ("correct", "revealed") and status == "wrong":
        return updated
    if entry.get("status") == "correct" and status == "revealed":
        return updated
    entry["status"] = status
    entry["answer"] = answer
    return updated


def xp_award(score: int, completed: bool, xp_before: int) -> tuple[int, int]:
    """Retorna (xp_total_acumulado_no_modulo, xp_ganho_nesta_chamada)."""
    before = max(0, min(100, int(xp_before or 0)))
    target = min(100, round(80 * score / 100) + (20 if completed else 0))
    total = max(before, target)
    return total, max(0, total - before)


# --- Validação/sanitização pura de boards (movido do tutor_engine) ---

import random as _random
import re as _re

LESSON_ACTIVITY_PLAN = [
    ("multiple_choice", "practice"),
    ("fill_blank", "practice"),
    ("multiple_choice", "practice"),
    ("reorder", "application"),
    ("translate", "application"),
    ("listen", "application"),
    ("fill_blank", "review"),
]

PORTUGUESE_MARKERS = {
    "de", "que", "um", "uma", "para", "com", "voce", "nao", "eu", "meu",
    "minha", "estou", "sou", "gosto", "hoje", "muito", "obrigado", "obrigada",
    "ola", "prazer", "como", "esta", "isso", "aqui", "tambem", "mas", "por",
    "tudo", "bem", "bom", "dia", "noite", "tarde", "onde", "quando", "porque",
    "sim", "nome", "chamo", "gosta", "poderia", "favor",
    "ela", "ele", "eles", "elas", "desde", "ja", "tem", "foi", "era", "seu", "sua",
}

STRONG_PORTUGUESE_MARKERS = {
    "voce", "nao", "obrigado", "obrigada", "ola", "estou", "sou", "gosto",
    "minha", "meu", "chamo", "gosta", "poderia", "favor", "tambem", "aqui",
    "isso", "esta", "muito",
}

BRAZILIAN_PORTUGUESE_MARKERS = {
    "voce", "nao", "obrigado", "obrigada", "ola", "estou", "sou", "gosto",
    "gosta", "chamo", "isso", "muito", "tambem", "poderia",
}


def clean_text(value: str) -> str:
    text = str(value or "").replace("|", " ")
    text = _re.sub(r"\s+", " ", text).strip()
    while len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1].strip()
    return text


def looks_like_list_text(value: str) -> bool:
    return bool(_re.search(r"['\"]\s*,\s*['\"]", str(value or "")))


def extract_first_sentence(value: str) -> str:
    text = str(value or "")
    if not looks_like_list_text(text):
        return clean_text(text)
    for pattern in (r'"([^"]{2,})"', r"'([^']{2,})'"):
        matches = _re.findall(pattern, text)
        if matches:
            return clean_text(matches[0])
    return clean_text(_re.sub(r"['\"]", " ", text))


def looks_like_portuguese(value: str) -> bool:
    text = str(value or "")
    if _re.search(r"[ãçõáéíóúâêôà]", text.lower()):
        return True
    return bool(set(normalize_answer(text).split()) & PORTUGUESE_MARKERS)


def looks_strongly_portuguese(value: str) -> bool:
    text = str(value or "")
    if _re.search(r"[ãçõáéíóúâêôà]", text.lower()):
        return True
    return bool(set(normalize_answer(text).split()) & STRONG_PORTUGUESE_MARKERS)


def looks_brazilian_portuguese(value: str) -> bool:
    text = str(value or "")
    if _re.search(r"[ãõç]", text.lower()):
        return True
    return bool(set(normalize_answer(text).split()) & BRAZILIAN_PORTUGUESE_MARKERS)


def is_suspicious_example(example: dict) -> bool:
    if not isinstance(example, dict):
        return True
    target = str(example.get("target_sentence", "")).strip()
    translation = str(example.get("portuguese_translation", "")).strip()
    if not target or not translation:
        return True
    if looks_like_list_text(target) or looks_like_list_text(translation):
        return True
    if '"' in target or "'" in target or "|" in target:
        return True
    if len(_re.findall(r"[.!?](?:\s|$)", target)) > 1:
        return True
    if _re.search(r"cognato|erro t[ií]pico|dica", translation, _re.I):
        return True
    return False


def shuffle_tokens(sentence: str, seed: int) -> list[str]:
    tokens = [token for token in str(sentence or "").split() if token]
    if len(tokens) < 2:
        return tokens
    original = list(tokens)
    rng = _random.Random(seed)
    for _ in range(8):
        rng.shuffle(tokens)
        if tokens != original:
            break
    return tokens


def sanitize_board(board: dict) -> dict:
    if not isinstance(board, dict):
        return {}
    activities = []
    for index, activity in enumerate(board.get("activities") or []):
        if not isinstance(activity, dict):
            continue
        activities.append({
            "index": index,
            "kind": activity.get("kind", ""),
            "phase": activity.get("phase", "practice"),
            "prompt": activity.get("prompt", ""),
            "instruction_pt": activity.get("instruction_pt", ""),
            "options": activity.get("options") or [],
            "hint_pt": activity.get("hint_pt", ""),
            "success_criteria": activity.get("success_criteria", ""),
            "has_audio": bool(activity.get("audio_text") or activity.get("answer")),
        })
    return {
        "title": board.get("title", ""),
        "explanation_pt": board.get("explanation_pt", ""),
        "examples": board.get("examples") or [],
        "common_pitfall_pt": board.get("common_pitfall_pt", ""),
        "consolidation_prompt": board.get("consolidation_prompt", ""),
        "source": board.get("source", ""),
        "activities": activities,
    }


def validate_activities(activities: list, language: str | None = None) -> list[str]:
    errors = []
    if not isinstance(activities, list) or len(activities) != len(LESSON_ACTIVITY_PLAN):
        return [f"gere exatamente {len(LESSON_ACTIVITY_PLAN)} atividades, na ordem pedida"]

    for index, ((kind, phase), activity) in enumerate(zip(LESSON_ACTIVITY_PLAN, activities)):
        prefix = f"atividade {index + 1}"
        if not isinstance(activity, dict):
            errors.append(f"{prefix} inválida")
            continue

        if activity.get("kind") != kind:
            errors.append(f"{prefix} deve ser do tipo {kind}")
        if activity.get("phase") != phase:
            errors.append(f"{prefix} deve estar na fase {phase}")
        errors.extend(_validate_activity_common(activity, prefix))
        errors.extend(_validate_activity_by_kind(kind, activity, prefix, language))

    return errors


def _validate_activity_common(activity: dict, prefix: str) -> list[str]:
    errors = []
    if not str(activity.get("prompt", "")).strip():
        errors.append(f"{prefix}: prompt vazio")
    if not str(activity.get("answer", "")).strip():
        errors.append(f"{prefix}: answer vazio")
    if looks_like_list_text(activity.get("prompt", "")) or looks_like_list_text(activity.get("answer", "")):
        errors.append(f"{prefix}: campo contém lista de frases em vez de uma frase")
    return errors


def _validate_activity_by_kind(kind: str, activity: dict, prefix: str, language: str | None) -> list[str]:
    errors = []
    prompt_text = str(activity.get("prompt", ""))
    answer_text = str(activity.get("answer", ""))

    if kind == "fill_blank":
        if not _re.search(r"_{3,}", prompt_text):
            errors.append(f"{prefix}: completar precisa de lacuna com ___")
        if len(answer_text.split()) > 3:
            errors.append(f"{prefix}: resposta de completar longa demais")
        return errors

    if kind == "reorder":
        if not str(activity.get("answer", "")).strip():
            errors.append(f"{prefix}: reorder sem frase resposta")
        elif (
            normalize_answer(prompt_text) == normalize_answer(answer_text)
            or normalize_answer(answer_text) in normalize_answer(prompt_text)
        ):
            errors.append(f"{prefix}: reordenar não pode entregar a frase pronta")
        return errors

    if kind == "listen":
        if not str(activity.get("audio_text") or activity.get("answer") or "").strip():
            errors.append(f"{prefix}: listen sem áudio")
        elif looks_like_list_text(activity.get("audio_text", "")):
            errors.append(f"{prefix}: áudio contém lista de frases")
        elif normalize_answer(answer_text) and normalize_answer(answer_text) in normalize_answer(prompt_text):
            errors.append(f"{prefix}: escuta não pode entregar o texto do áudio")
        return errors

    if kind == "translate":
        if not looks_like_portuguese(prompt_text):
            errors.append(f"{prefix}: tradução precisa de frase em português")
        if language == "en" and looks_strongly_portuguese(answer_text):
            errors.append(f"{prefix}: resposta da tradução deve estar em inglês")
        if language == "es" and looks_brazilian_portuguese(answer_text):
            errors.append(f"{prefix}: resposta da tradução deve estar em espanhol")
        return errors

    if kind == "multiple_choice":
        options = [str(o).strip() for o in (activity.get("options") or []) if str(o).strip()]
        if any(looks_like_list_text(option) for option in options):
            errors.append(f"{prefix}: opção contém lista de frases")
        if len(options) < 2:
            errors.append(f"{prefix}: múltipla escolha precisa de 2+ opções")
        elif normalize_answer(activity.get("answer", "")) not in {normalize_answer(o) for o in options}:
            errors.append(f"{prefix}: a resposta correta não está entre as opções")
        return errors

    return errors


def postprocess_activities(activities: list, module_id: int) -> list[dict]:
    cleaned = []
    for index, activity in enumerate(activities or []):
        if not isinstance(activity, dict):
            cleaned.append(activity)
            continue

        item = {
            "kind": activity.get("kind", ""),
            "phase": activity.get("phase", "practice"),
            "prompt": clean_text(activity.get("prompt", "")),
            "instruction_pt": clean_text(activity.get("instruction_pt", "")),
            "options": [clean_text(o) for o in (activity.get("options") or []) if clean_text(o)],
            "answer": clean_text(activity.get("answer", "")),
            "acceptable_answers": [clean_text(o) for o in (activity.get("acceptable_answers") or []) if clean_text(o)],
            "hint_pt": clean_text(activity.get("hint_pt", "")),
            "explanation_pt": clean_text(activity.get("explanation_pt", "")),
            "success_criteria": clean_text(activity.get("success_criteria", "")),
            "audio_text": clean_text(activity.get("audio_text", "")),
        }
        _postprocess_by_kind(item["kind"], item, module_id, index)
        cleaned.append(item)
    return cleaned


def _postprocess_by_kind(kind: str, item: dict, module_id: int, index: int) -> None:
    if kind == "reorder":
        item["options"] = shuffle_tokens(item["answer"], module_id * 100 + index)
        return

    if kind == "multiple_choice":
        seen = set()
        deduped = []
        for option in item["options"]:
            key = normalize_answer(option)
            if key and key not in seen:
                seen.add(key)
                deduped.append(option)
        if item["answer"] and normalize_answer(item["answer"]) not in seen:
            deduped.append(item["answer"])
        if len(deduped) < 2:
            deduped.append("—")
        if len(deduped) >= 2:
            _random.Random(module_id * 1000 + index * 37 + len(item["answer"])).shuffle(deduped)
        item["options"] = deduped
        return

    if kind == "listen":
        if not item["audio_text"]:
            item["audio_text"] = item["answer"]
        elif not item["answer"]:
            item["answer"] = item["audio_text"]
        elif len(normalize_answer(item["audio_text"])) < len(normalize_answer(item["answer"])):
            item["audio_text"] = item["answer"]
        else:
            item["answer"] = item["audio_text"]


def validate_board(board: dict, language: str | None = None) -> list[str]:
    if not isinstance(board, dict):
        return ["board inválido"]
    errors = []
    if not str(board.get("title", "")).strip():
        errors.append("title vazio")
    if not str(board.get("explanation_pt", "")).strip():
        errors.append("explanation_pt vazio")
    if not str(board.get("common_pitfall_pt", "")).strip():
        errors.append("common_pitfall_pt vazio")
    if len(board.get("examples") or []) != 3:
        errors.append("examples deve ter exatamente 3 itens")
    errors.extend(validate_activities(board.get("activities") or [], language))
    return errors


def validate_theory(data: dict) -> list[str]:
    errors = []
    if not str(data.get("title", "")).strip():
        errors.append("title vazio")
    if not str(data.get("explanation_pt", "")).strip():
        errors.append("explanation_pt vazio")
    if not str(data.get("common_pitfall_pt", "")).strip():
        errors.append("common_pitfall_pt vazio")
    if looks_like_list_text(data.get("title", "")):
        errors.append("title contém lista de frases")
    examples = data.get("examples") or []
    if len(examples) != 3:
        errors.append("examples deve ter exatamente 3 itens")
    for index, example in enumerate(examples):
        errors.extend(_validate_example(example, index + 1))
    return errors


def _validate_example(example: dict, number: int) -> list[str]:
    errors = []
    prefix = f"exemplo {number}"
    if not isinstance(example, dict):
        errors.append(f"{prefix} inválido")
        return errors
    if not str(example.get("target_sentence", "")).strip():
        errors.append(f"{prefix}: target_sentence vazio")
    if not str(example.get("portuguese_translation", "")).strip():
        errors.append(f"{prefix}: portuguese_translation vazio")
    if looks_like_list_text(example.get("target_sentence", "")) or looks_like_list_text(
        example.get("portuguese_translation", "")
    ):
        errors.append(f"{prefix}: contém lista de frases em vez de uma frase")
    return errors


# Aliases com os nomes históricos usados pelo motor/testes.
_clean_text = clean_text
_looks_like_list_text = looks_like_list_text
_extract_first_sentence = extract_first_sentence
_looks_like_portuguese = looks_like_portuguese
_looks_strongly_portuguese = looks_strongly_portuguese
_looks_brazilian_portuguese = looks_brazilian_portuguese
_is_suspicious_example = is_suspicious_example
_shuffle_tokens = shuffle_tokens
_validate_activities = validate_activities
_postprocess_activities = postprocess_activities
_validate_theory = validate_theory
