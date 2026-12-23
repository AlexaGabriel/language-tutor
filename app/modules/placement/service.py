"""Serviço de aplicação do teste de nível: sorteio, correção e escrita.

A correção objetiva é determinística (banco validado + domínio puro); a
única parte com IA é o juiz da produção escrita, sempre opcional — se ele
falhar, o resultado objetivo é devolvido com a escrita marcada como não
avaliada.
"""

import json
import random
from pathlib import Path

from app import database as db
from app.modules.placement import domain
from app.modules.placement.schemas import PlacementSubmitRequest, PlacementWritingEvaluation
from app.shared.errors import NotFoundError, OllamaServiceError, ValidationAppError
from app.shared.normalization import normalize_answer

SEED_PATH = Path(__file__).resolve().parents[2] / "placement_seed.json"
MAX_LISTEN_PLAYS = 2

_seed_cache: dict | None = None
_audio_cache: dict[str, str] = {}


def load_seed() -> dict:
    global _seed_cache
    if _seed_cache is None:
        with SEED_PATH.open(encoding="utf-8") as handle:
            _seed_cache = json.load(handle)
    return _seed_cache


def _default_tts(text: str, lang_code: str, level: str) -> str:
    from app.tutor_engine import synthesize_base64_wav

    return synthesize_base64_wav(text, lang_code, level)


LANGUAGE_NAMES = {"en": "English", "es": "Spanish"}


def judge_writing(prompt_target: str, text: str, lang_code: str = "en") -> PlacementWritingEvaluation:
    """Juiz CEFR da escrita aberta (rubrica 0–5 por critério)."""
    from app.platform.ai.client import default_client

    language_name = LANGUAGE_NAMES.get(lang_code, lang_code)
    prompt = f"""
You are an expert {language_name} placement examiner. Assess the student's free writing
against the CEFR scale (A1 absolute beginner to C1 advanced). Judge the text on
its own merits — do not reward length alone, but very short texts cannot show
range, so they will naturally score low.

Writing prompt shown to the student: "{prompt_target}"
Student text:
\"\"\"
{str(text or '').strip()}
\"\"\"

Rules:
- 'level': the single CEFR level (A1, A2, B1, B2 or C1) that best fits the
  overall performance — grammar range/accuracy, vocabulary range, coherence.
- Scores are integers 0-5 per criterion (task fulfilment, grammar, vocabulary,
  coherence), calibrated to the level you assigned.
- 'explanation_pt': 1-2 sentences in Brazilian Portuguese naming the level and
  the single most important thing to improve.
- 'corrected_excerpt': a short natural rewrite of one representative excerpt
  of the student's text, in {language_name} (not a full rewrite).
"""
    data = default_client().chat_json(
        [{"role": "user", "content": prompt}],
        PlacementWritingEvaluation.model_json_schema(),
        0.1,
    )
    evaluation = PlacementWritingEvaluation.model_validate(data)
    if evaluation.level not in domain.LEVEL_ORDER:
        evaluation.level = ""
    for field in ("task_score", "grammar_score", "vocabulary_score", "coherence_score"):
        setattr(evaluation, field, max(0, min(5, int(getattr(evaluation, field) or 0))))
    return evaluation


def _require_bank_lang(lang_code: str) -> str:
    seed = load_seed()
    languages = seed.get("languages") or ["en"]
    if lang_code not in languages:
        raise ValidationAppError(
            f"O teste de nível não está disponível para o idioma '{lang_code}'."
        )
    return lang_code


def _module_title_for(topic_label: str, modules: list[dict]) -> str:
    label_norm = normalize_answer(topic_label)
    if not label_norm:
        return ""
    for module in modules:
        title_norm = normalize_answer(module.get("title", ""))
        if label_norm in title_norm or title_norm in label_norm:
            return str(module.get("title", ""))
    return ""


class PlacementService:
    def __init__(self, tts_fn=None, judge_fn=None, rng: random.Random | None = None):
        self._tts = tts_fn or _default_tts
        self._judge = judge_fn or judge_writing
        self._rng = rng

    # -- início ------------------------------------------------------------
    def start_test(self, lang_code: str) -> dict:
        _require_bank_lang(lang_code)
        seed = load_seed()
        drawn = domain.plan_test(seed["questions"], lang=lang_code, rng=self._rng)
        prompts = [
            prompt for prompt in seed["writing_prompts"]
            if str(prompt.get("lang", "en")) == lang_code
        ]
        if not prompts:
            raise ValidationAppError("Banco sem propostas de escrita para este idioma.")
        prompt = self._rng.choice(prompts) if self._rng else random.choice(prompts)

        attempt_id = db.create_placement_attempt(
            lang_code,
            {
                "question_ids": [item["id"] for item in drawn],
                "writing_prompt_id": prompt["id"],
            },
        )

        questions = []
        for item in drawn:
            public = {
                "id": item["id"],
                "kind": item["skill"],
                "prompt": item["prompt"],
                "options": list(item["options"]),
            }
            if item["skill"] == "reading":
                public["passage"] = item.get("passage", "")
            if item["skill"] == "listening":
                # Áudio sob demanda (POST /audio): sintetizar aqui atrasava o
                # /start inteiro na primeira carga dos modelos de voz.
                public["max_plays"] = MAX_LISTEN_PLAYS
                public["has_audio"] = True
            questions.append(public)

        return {
            "attempt_id": attempt_id,
            "lang": lang_code,
            "current_level": db.get_level(lang_code),
            "questions": questions,
            "writing_prompt": {
                "id": prompt["id"],
                "lang": lang_code,
                "prompt_pt": prompt.get("prompt_pt", ""),
                "prompt_target": prompt.get(f"prompt_{lang_code}", ""),
            },
        }

    # -- áudio sob demanda ---------------------------------------------------
    def question_audio(self, lang_code: str, attempt_id: int, question_id: str) -> dict:
        """Síntese preguiçosa do áudio de uma questão de escuta da tentativa."""
        _require_bank_lang(lang_code)
        attempt = db.get_placement_attempt(attempt_id)
        if attempt is None or attempt.get("language") != lang_code:
            raise NotFoundError("Tentativa", attempt_id)
        if attempt.get("status") != "pending":
            raise ValidationAppError("Esta tentativa já foi enviada.")
        plan = attempt.get("answers_json") or {}
        question_ids = [str(qid) for qid in (plan.get("question_ids") or [])]
        if question_id not in question_ids:
            raise ValidationAppError("Pergunta fora desta tentativa.")
        seed = load_seed()
        item = next(
            (
                q for q in seed["questions"]
                if str(q["id"]) == question_id
                and str(q.get("lang", "en")) == lang_code
            ),
            None,
        )
        if item is None or item.get("skill") != "listening":
            raise ValidationAppError("Esta pergunta não tem áudio.")

        cache_key = f"{lang_code}:{question_id}"
        if cache_key not in _audio_cache:
            try:
                audio = self._tts(item.get("audio_text", ""), lang_code, item["level"])
            except Exception as error:
                raise OllamaServiceError(
                    "Serviço de áudio indisponível no momento."
                ) from error
            if not audio:
                raise OllamaServiceError("Serviço de áudio indisponível no momento.")
            _audio_cache[cache_key] = audio
        return {"question_id": question_id, "audio_base64": _audio_cache[cache_key]}

    # -- envio/correção ------------------------------------------------------
    def submit_test(self, req: PlacementSubmitRequest) -> dict:
        _require_bank_lang(req.lang)
        seed = load_seed()
        by_id = {
            str(item["id"]): item for item in seed["questions"]
            if str(item.get("lang", "en")) == req.lang
        }

        attempt = db.get_placement_attempt(req.attempt_id)
        if attempt is None or attempt.get("language") != req.lang:
            raise NotFoundError("Tentativa", req.attempt_id)
        if attempt.get("status") != "pending":
            raise ValidationAppError("Esta tentativa já foi enviada.")
        plan = attempt.get("answers_json") or {}
        question_ids = [str(qid) for qid in (plan.get("question_ids") or []) if str(qid) in by_id]
        if not question_ids:
            raise ValidationAppError("Tentativa inválida: nenhuma pergunta vinculada.")
        writing_prompt_id = str(plan.get("writing_prompt_id") or req.writing_prompt_id or "")
        prompt_by_id = {str(p["id"]): p for p in seed["writing_prompts"]}
        prompt = prompt_by_id.get(writing_prompt_id) or {"id": writing_prompt_id, f"prompt_{req.lang}": ""}
        if str(prompt.get("lang", "en")) != req.lang:
            prompt = {"id": writing_prompt_id, f"prompt_{req.lang}": ""}
        prompt_target = str(prompt.get(f"prompt_{req.lang}", ""))

        given: dict[str, str] = {}
        for answer in req.answers:
            if answer.id not in question_ids:
                raise ValidationAppError(f"Pergunta fora desta tentativa: {answer.id}")
            given[answer.id] = answer.answer or ""

        scored: list[dict] = []
        detail: list[dict] = []
        for qid in question_ids:
            item = by_id[qid]
            user_answer = given.get(qid, "")
            correct = bool(user_answer.strip()) and (
                normalize_answer(user_answer) == normalize_answer(item["answer"])
            )
            scored.append({
                "level": item["level"],
                "skill": item["skill"],
                "topic_key": item.get("topic_key", ""),
                "topic_label_pt": item.get("topic_label_pt", ""),
                "correct": correct,
            })
            detail.append({
                "id": qid,
                "level": item["level"],
                "skill": item["skill"],
                "topic_label_pt": item.get("topic_label_pt", ""),
                "prompt": item["prompt"],
                "passage": item.get("passage", ""),
                "user_answer": user_answer,
                "correct_answer": item["answer"],
                "correct": correct,
                "explanation_pt": item.get("explanation_pt", ""),
            })

        # Escrita: juiz opcional, nunca bloqueia o resultado objetivo.
        writing_text = (req.writing or "").strip()
        if len(writing_text) > 2000:
            raise ValidationAppError(
                "A escrita pode ter no máximo 2000 caracteres."
            )
        writing_evaluation = None
        writing_level = None
        if writing_text:
            try:
                writing_evaluation = self._judge(prompt_target, writing_text, req.lang)
                writing_level = writing_evaluation.level or None
            except Exception:
                writing_evaluation = None
                writing_level = None

        per_level = domain.level_stats(scored)
        per_skill = domain.skill_stats(scored)
        strengths, weaknesses = domain.topic_stats(scored)
        estimate = domain.estimate_level(per_level, writing_level=writing_level)

        try:
            modules = (db.get_curriculum(req.lang) or {}).get("modules") or []
        except Exception:
            modules = []
        for weakness in weaknesses:
            weakness["module_title"] = _module_title_for(weakness["label_pt"], modules)

        scores = {
            "per_level": per_level,
            "per_skill": per_skill,
            "estimate": estimate,
        }
        answers_payload = {
            "question_ids": question_ids,
            "writing_prompt_id": writing_prompt_id,
            "detail": detail,
        }
        db.save_placement_result(
            req.attempt_id,
            estimate["estimated_level"],
            estimate["confidence"],
            scores,
            answers_payload,
            writing_text=writing_text,
            writing_level=writing_level or "",
        )
        db.record_study_event(req.lang, "placement_completed")

        return {
            "attempt_id": req.attempt_id,
            "lang": req.lang,
            "current_level": db.get_level(req.lang),
            **estimate,
            "per_level": per_level,
            "per_skill": per_skill,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "items": detail,
            "writing": {
                "prompt_id": writing_prompt_id,
                "text": writing_text,
                "evaluation": writing_evaluation.model_dump() if writing_evaluation else None,
            },
        }

    # -- histórico ---------------------------------------------------------
    def history(self, lang_code: str) -> list[dict]:
        _require_bank_lang(lang_code)
        attempts = []
        for row in db.list_placement_attempts(lang_code):
            scores = row.get("scores_json") or {}
            attempts.append({
                "id": row["id"],
                "created_at": row.get("created_at", ""),
                "estimated_level": row.get("estimated_level", ""),
                "confidence": row.get("confidence", ""),
                "writing_level": row.get("writing_level", ""),
                "borderline_next": (scores.get("estimate") or {}).get("borderline_next"),
                "per_level": scores.get("per_level") or {},
                "per_skill": scores.get("per_skill") or {},
            })
        return attempts
