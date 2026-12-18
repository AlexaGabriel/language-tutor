"""Domínio puro do teste de nível: validação do banco, sorteio e pontuação.

Sem HTTP, sem SQL, sem IA — a correção objetiva é determinística e testável.
Regras do nível estimado (ver docs do recurso):
- nível dominado = >= 2/3 de acertos nos itens daquele nível;
- estimado = maior nível dominado, com rebaixamento de 1 nível se algum
  nível inferior ficar abaixo de 50% (perfil irregular: possível chute);
- limítrofe para o próximo nível quando o estimado falha por pouco
  (<80%) e o seguinte fica na faixa 50–66%;
- escrita só ajusta confiança/limítrofe, nunca move o nível sozinha.
"""

import random

from app.shared.normalization import normalize_answer

LEVEL_ORDER = ["A1", "A2", "B1", "B2", "C1"]
SKILLS = ("grammar", "vocab", "reading", "listening")

# Forma do teste: itens por nível/habilidade sorteados do banco.
TEST_BLUEPRINT = {"grammar": 2, "vocab": 2, "reading": 1, "listening": 1}
# Mínimo no banco para a forma ser sorteável com variação.
MIN_BANK_PER_LEVEL_SKILL = {"grammar": 4, "vocab": 4, "reading": 2, "listening": 2}

DOMINANCE_RATIO = 2 / 3


def validate_seed(data) -> list[str]:
    """Valida o banco congelado (placement_seed.json); [] = banco íntegro."""
    errors = []
    if not isinstance(data, dict):
        return ["seed deve ser um objeto JSON"]
    languages = data.get("languages")
    if not isinstance(languages, list) or not languages or any(
        not isinstance(lang, str) or not lang.strip() for lang in languages
    ):
        return ["seed.languages deve ser uma lista não vazia de códigos"]
    languages = [lang.strip() for lang in languages]
    if len(set(languages)) != len(languages):
        errors.append("seed.languages com códigos duplicados")

    questions = data.get("questions")
    if not isinstance(questions, list) or not questions:
        return ["seed.questions deve ser uma lista não vazia"]

    seen_ids = set()
    counts: dict[tuple[str, str, str], int] = {}
    for index, item in enumerate(questions):
        where = f"pergunta {index + 1}"
        if not isinstance(item, dict):
            errors.append(f"{where}: item inválido")
            continue
        qid = str(item.get("id", "")).strip()
        where = f"pergunta {qid or index + 1}"
        if not qid:
            errors.append(f"{where}: id vazio")
        elif qid in seen_ids:
            errors.append(f"{where}: id duplicado")
        seen_ids.add(qid)
        lang = str(item.get("lang", "")).strip()
        level = str(item.get("level", "")).strip()
        skill = str(item.get("skill", "")).strip()
        if lang not in languages:
            errors.append(f"{where}: lang inválido ({lang!r})")
        if level not in LEVEL_ORDER:
            errors.append(f"{where}: level inválido ({level!r})")
        if skill not in SKILLS:
            errors.append(f"{where}: skill inválida ({skill!r})")
        counts[(lang, level, skill)] = counts.get((lang, level, skill), 0) + 1
        if not str(item.get("prompt", "")).strip():
            errors.append(f"{where}: prompt vazio")
        if not str(item.get("explanation_pt", "")).strip():
            errors.append(f"{where}: explanation_pt vazio")
        if not str(item.get("topic_label_pt", "")).strip():
            errors.append(f"{where}: topic_label_pt vazio")
        options = [str(o).strip() for o in (item.get("options") or [])]
        if len(options) != 4 or any(not o for o in options):
            errors.append(f"{where}: precisa de exatamente 4 alternativas não vazias")
        elif len({normalize_answer(o) for o in options}) != 4:
            errors.append(f"{where}: alternativas duplicadas")
        answer = str(item.get("answer", "")).strip()
        if not answer:
            errors.append(f"{where}: answer vazio")
        elif options and normalize_answer(answer) not in {normalize_answer(o) for o in options}:
            errors.append(f"{where}: a resposta correta não está entre as alternativas")
        if skill == "reading" and not str(item.get("passage", "")).strip():
            errors.append(f"{where}: leitura sem passage")
        if skill == "listening" and not str(item.get("audio_text", "")).strip():
            errors.append(f"{where}: escuta sem audio_text")

    for lang in languages:
        for level in LEVEL_ORDER:
            for skill, minimum in MIN_BANK_PER_LEVEL_SKILL.items():
                if counts.get((lang, level, skill), 0) < minimum:
                    errors.append(
                        f"banco insuficiente: {lang}/{level}/{skill} tem "
                        f"{counts.get((lang, level, skill), 0)} (mínimo {minimum})"
                    )

    prompts = data.get("writing_prompts")
    if not isinstance(prompts, list) or not prompts:
        errors.append("seed precisa de writing_prompts")
        return errors
    ids = [str(p.get("id", "")).strip() for p in prompts if isinstance(p, dict)]
    if len(ids) != len(prompts) or len(set(ids)) != len(ids) or any(not i for i in ids):
        errors.append("writing_prompts com ids inválidos/duplicados")
    per_lang: dict[str, int] = {}
    for prompt in prompts:
        if not isinstance(prompt, dict):
            errors.append("writing_prompt inválido")
            continue
        lang = str(prompt.get("lang", "en")).strip()
        if lang not in languages:
            errors.append(f"writing_prompt {prompt.get('id')}: lang inválido ({lang!r})")
            continue
        per_lang[lang] = per_lang.get(lang, 0) + 1
        if not str(prompt.get("prompt_pt", "")).strip():
            errors.append(f"writing_prompt {prompt.get('id')}: prompt_pt vazio")
        if not str(prompt.get(f"prompt_{lang}", "")).strip():
            errors.append(f"writing_prompt {prompt.get('id')}: prompt_{lang} vazio")
    for lang in languages:
        if per_lang.get(lang, 0) < 3:
            errors.append(f"seed precisa de ao menos 3 writing_prompts para {lang}")
    return errors


def plan_test(
    questions: list[dict],
    lang: str = "en",
    rng: random.Random | None = None,
) -> list[dict]:
    """Sorteia a forma do teste: TEST_BLUEPRINT itens por nível, embaralhados."""
    rng = rng or random.Random()
    drawn: list[dict] = []
    for level in LEVEL_ORDER:
        for skill, amount in TEST_BLUEPRINT.items():
            pool = [
                dict(item)
                for item in questions
                if str(item.get("lang", "en")) == lang
                and item.get("level") == level
                and item.get("skill") == skill
            ]
            if len(pool) < amount:
                raise ValueError(f"Banco insuficiente para {level}/{skill}.")
            rng.shuffle(pool)
            drawn.extend(pool[:amount])
    rng.shuffle(drawn)
    return drawn


def _stats(items: list[dict], key: str, order) -> dict:
    stats = {}
    for name in order:
        subset = [item for item in items if item.get(key) == name]
        total = len(subset)
        correct = sum(1 for item in subset if item.get("correct"))
        stats[name] = {
            "correct": correct,
            "total": total,
            "pct": round(100 * correct / total) if total else 0,
        }
    return stats


def level_stats(items: list[dict]) -> dict:
    return _stats(items, "level", LEVEL_ORDER)


def skill_stats(items: list[dict]) -> dict:
    return _stats(items, "skill", SKILLS)


def topic_stats(items: list[dict]) -> tuple[list[dict], list[dict]]:
    """(pontos fortes, pontos fracos) agregados por tópico."""
    grouped: dict[str, dict] = {}
    for item in items:
        key = str(item.get("topic_key") or item.get("topic_label_pt") or "?")
        entry = grouped.setdefault(key, {
            "topic_key": key,
            "label_pt": str(item.get("topic_label_pt") or key),
            "correct": 0,
            "wrong": 0,
        })
        entry["correct" if item.get("correct") else "wrong"] += 1
    weaknesses = sorted(
        (entry for entry in grouped.values() if entry["wrong"] > entry["correct"]),
        key=lambda entry: (-entry["wrong"], entry["label_pt"]),
    )
    strengths = sorted(
        (entry for entry in grouped.values()
         if entry["correct"] >= 2 and entry["wrong"] == 0),
        key=lambda entry: entry["label_pt"],
    )
    return strengths, weaknesses


def estimate_level(per_level: dict, writing_level: str | None = None) -> dict:
    """Aplica as regras de estimativa (puro; ver docstring do módulo)."""
    def ratio(level: str) -> float:
        stats = per_level.get(level) or {}
        total = int(stats.get("total") or 0)
        return (int(stats.get("correct") or 0) / total) if total else 0.0

    dominated = [level for level in LEVEL_ORDER if ratio(level) >= DOMINANCE_RATIO]
    candidate = dominated[-1] if dominated else "A1"
    candidate_idx = LEVEL_ORDER.index(candidate)
    below_floor = candidate == "A1" and not dominated

    irregular = any(
        ratio(level) < 0.5
        for level in LEVEL_ORDER[:candidate_idx]
        if (per_level.get(level) or {}).get("total")
    )
    estimated_idx = candidate_idx
    if irregular and candidate_idx > 0:
        estimated_idx = candidate_idx - 1
    estimated = LEVEL_ORDER[estimated_idx]

    next_level = LEVEL_ORDER[estimated_idx + 1] if estimated_idx + 1 < len(LEVEL_ORDER) else None
    borderline_next = None
    if next_level and ratio(estimated) < 0.8 and 0.5 <= ratio(next_level) < DOMINANCE_RATIO:
        borderline_next = next_level

    writing_divergent = False
    writing_supports_next = False
    if writing_level in LEVEL_ORDER:
        diff = LEVEL_ORDER.index(writing_level) - estimated_idx
        writing_divergent = abs(diff) >= 2
        writing_supports_next = bool(borderline_next) and diff >= 1

    next_ratio = ratio(next_level) if next_level else 0.0
    if irregular or writing_divergent:
        confidence = "baixa"
    elif ratio(estimated) >= 0.8 and (next_level is None or next_ratio <= 0.34):
        confidence = "alta"
    else:
        confidence = "média"

    return {
        "estimated_level": estimated,
        "borderline_next": borderline_next,
        "confidence": confidence,
        "irregular": irregular,
        "below_floor": below_floor if estimated == "A1" else False,
        "at_ceiling": estimated == "C1",
        "writing_level": writing_level if writing_level in LEVEL_ORDER else None,
        "writing_divergent": writing_divergent,
        "writing_supports_next": writing_supports_next,
    }
