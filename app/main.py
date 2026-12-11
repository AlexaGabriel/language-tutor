import os
import json
import tempfile
import threading
from pathlib import Path
from urllib.parse import quote_plus
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, ValidationError

from app.database import (
    init_db, get_level, set_level, log_mistake,
    get_review_items, increment_review, get_stats,
    save_flashcard, get_flashcards, increment_flashcard, grade_flashcard,
    update_flashcard, delete_flashcard,
    get_static_lesson_board, get_lesson_judgement, set_lesson_judgement,
    get_session_context, update_session_scenario, save_chat_message,
    get_chat_history, clear_chat_history, update_session_summary,
    get_curriculum, get_module, set_module_in_progress,
    get_lesson_snapshot, get_lesson_board, save_lesson_board,
    update_module_progress, unlock_next_module,
    reset_lesson, add_xp, get_student_progress, maybe_inject_remedials,
    get_memories, delete_memory, clear_memories,
)
from app.tutor_engine import (
    LANGUAGES, LEVEL_CONFIGS, SCENARIOS, synthesize_base64_wav,
    transcribe_audio_file, generate_tutor_turn,
    generate_reading_exercise, evaluate_reading_answer,
    translate_term_detailed, translate_text_detailed,
    update_long_term_memory, extract_and_store_memories,
    generate_lesson_board, validate_board, sanitize_board,
    evaluate_activity, activity_feedback, judge_lesson_answer, normalize_answer,
)

init_db()
app = FastAPI(title="Personal AI Language Tutor")
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# --- Schemas ---
class ChatRequest(BaseModel):
    lang: str
    message: str
    history: list[dict] = []

class LevelRequest(BaseModel):
    lang: str
    level: str

class ScenarioRequest(BaseModel):
    lang: str
    scenario: str

class ReadRequest(BaseModel):
    lang: str
    topic: str = ""

class ReadingAnswerRequest(BaseModel):
    lang: str
    passage_text: str
    question: str
    answer: str

class TTSRequest(BaseModel):
    lang: str
    text: str

class FlashcardCreateRequest(BaseModel):
    lang: str
    level: str
    term: str
    translation: str
    context_title: str = ""

class FlashcardGradeRequest(BaseModel):
    grade: str

class TranslateRequest(BaseModel):
    lang: str
    term: str
    context: str = ""
    mode: str = "term"

class LessonCheckRequest(BaseModel):
    activity_index: int
    answer: str

class LessonRevealRequest(BaseModel):
    activity_index: int

class LessonAdvanceRequest(BaseModel):
    activity_index: int

class FlashcardUpdateRequest(BaseModel):
    term: str
    translation: str
    context_title: str = ""
    level: str | None = None


def _require_lang(lang: str) -> str:
    if lang not in LANGUAGES:
        raise HTTPException(status_code=400, detail="Idioma não suportado.")
    return lang


def _require_level(level: str) -> str:
    if level not in LEVEL_CONFIGS:
        raise HTTPException(status_code=400, detail="Nível inválido.")
    return level

# --- Rotas ---
@app.get("/")
def serve_home():
    return FileResponse(str(STATIC_DIR / "index.html"))

@app.get("/api/init/{lang}")
def init_session(lang: str):
    _require_lang(lang)
    level = get_level(lang)
    ctx = get_session_context(lang)
    scenario = ctx.get("scenario", "daily")
    history = get_chat_history(lang, limit=25)

    if not history:
        scenario_data = SCENARIOS.get(scenario, SCENARIOS["daily"])
        initial_msg = scenario_data[f"{lang}_init"].get(level) or scenario_data[f"{lang}_init"]["B1"]
        save_chat_message(lang, scenario, "assistant", initial_msg)
        history = [{"role": "assistant", "content": initial_msg, "correction": None}]
        audio_b64 = synthesize_base64_wav(initial_msg, lang, level)
    else:
        audio_b64 = ""

    return {
        "lang": lang,
        "level": level,
        "scenario": scenario,
        "memory_summary": ctx.get("summary", ""),
        "history": history,
        "audio_base64": audio_b64
    }

@app.post("/api/level")
def update_level(req: LevelRequest):
    _require_lang(req.lang)
    _require_level(req.level)
    set_level(req.lang, req.level)
    return init_session(req.lang)

@app.post("/api/scenario")
def change_scenario(req: ScenarioRequest):
    _require_lang(req.lang)
    if req.scenario not in SCENARIOS:
        raise HTTPException(status_code=400, detail="Cenário inválido.")
    update_session_scenario(req.lang, req.scenario)
    return init_session(req.lang)

@app.post("/api/chat/reset/{lang}")
def reset_chat(lang: str):
    _require_lang(lang)
    old_history = get_chat_history(lang, limit=12)
    if len(old_history) >= 2:
        threading.Thread(
            target=update_long_term_memory,
            args=(lang, [{"role": m["role"], "content": m["content"]} for m in old_history]),
            daemon=True,
        ).start()
    clear_chat_history(lang)
    return init_session(lang)

def _process_turn(lang: str, user_text: str) -> dict:
    _require_lang(lang)
    level = get_level(lang)
    ctx = get_session_context(lang)
    scenario = ctx.get("scenario", "daily")

    db_history = [{"role": m["role"], "content": m["content"]} for m in get_chat_history(lang, limit=12)]
    tutor_resp = generate_tutor_turn(lang, level, db_history, user_text)
    corr_dict = tutor_resp.model_dump()

    save_chat_message(lang, scenario, "user", user_text)
    save_chat_message(lang, scenario, "assistant", tutor_resp.spoken_reply, corr_dict)
    log_mistake(
        lang, level, user_text,
        tutor_resp.has_error, tutor_resp.corrected_sentence,
        tutor_resp.grammar_topic, tutor_resp.explanation_pt
    )
    maybe_inject_remedials(lang)

    updated_hist = get_chat_history(lang, limit=20)
    user_turns = sum(1 for message in updated_hist if message["role"] == "user")
    if user_turns and user_turns % 4 == 0:
        threading.Thread(
            target=extract_and_store_memories,
            args=(
                lang,
                [{"role": m["role"], "content": m["content"]} for m in updated_hist],
            ),
            kwargs={"source": "chat"},
            daemon=True,
        ).start()

    audio_b64 = synthesize_base64_wav(tutor_resp.spoken_reply, lang, level)
    return {
        "user_text": user_text,
        "tutor": corr_dict,
        "audio_base64": audio_b64
    }

@app.post("/api/chat")
def chat_text(req: ChatRequest):
    return _process_turn(req.lang, req.message)

@app.post("/api/audio")
async def chat_audio(
    lang: str = Form(...),
    history: str = Form("[]"),
    audio: UploadFile = File(...)
):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        tmp.write(await audio.read())
        tmp_path = tmp.name

    try:
        transcribed = transcribe_audio_file(tmp_path, lang)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    if not transcribed:
        return {"empty": True}

    result = _process_turn(lang, transcribed)
    result["empty"] = False
    return result

@app.post("/api/read")
def create_reading(req: ReadRequest):
    _require_lang(req.lang)
    level = get_level(req.lang)
    reading = generate_reading_exercise(req.lang, level, req.topic)
    question_audio = synthesize_base64_wav(reading.comprehension_question, req.lang, level)
    return {
        "level": level,
        "reading": reading.model_dump(),
        "question_audio_base64": question_audio
    }

@app.post("/api/read/answer")
def answer_reading(req: ReadingAnswerRequest):
    _require_lang(req.lang)
    level = get_level(req.lang)
    tutor_resp = evaluate_reading_answer(req.lang, level, req.passage_text, req.question, req.answer)
    log_mistake(
        req.lang, level, req.answer,
        tutor_resp.has_error, tutor_resp.corrected_sentence,
        tutor_resp.grammar_topic, tutor_resp.explanation_pt
    )
    maybe_inject_remedials(req.lang)
    audio_b64 = synthesize_base64_wav(tutor_resp.spoken_reply, req.lang, level)
    return {
        "tutor": tutor_resp.model_dump(),
        "audio_base64": audio_b64
    }

@app.post("/api/tts")
def speak_custom_text(req: TTSRequest):
    _require_lang(req.lang)
    level = get_level(req.lang)
    audio_b64 = synthesize_base64_wav(req.text, req.lang, level)
    return {"audio_base64": audio_b64}

@app.get("/api/review/{lang}")
def get_reviews(lang: str):
    _require_lang(lang)
    return {"items": get_review_items(lang)}

@app.post("/api/review/{mistake_id}/done")
def mark_reviewed(mistake_id: int):
    increment_review(mistake_id)
    return {"ok": True}

@app.post("/api/translate")
@app.post("/api/flashcards/translate")
def translate_flashcard_term(req: TranslateRequest):
    _require_lang(req.lang)
    if not req.term.strip():
        raise HTTPException(status_code=400, detail="Informe o termo para traduzir.")
    level = get_level(req.lang)
    if req.mode == "text":
        result = translate_text_detailed(req.lang, req.term, level)
    else:
        result = translate_term_detailed(req.lang, req.term, req.context, level)
    return {
        "translation": result.get("translation", ""),
        "alternatives": result.get("alternatives", []),
        "source": result.get("source", "llm"),
    }


@app.get("/api/videos/{lang}")
def lesson_videos(lang: str, level: str = "A1", theme: str = "", title: str = ""):
    if lang not in ("en", "es"):
        raise HTTPException(status_code=404, detail="Idioma não suportado.")
    try:
        with open(Path(__file__).resolve().parent / "videos_seed.json", encoding="utf-8") as handle:
            catalog = json.load(handle)
    except (OSError, ValueError):
        return {"videos": [], "search_url": ""}

    videos = catalog.get(lang, [])
    matched = [
        video
        for video in videos
        if level in video.get("levels", []) and (not theme or theme in video.get("themes", []))
    ]
    if len(matched) < 2:
        matched = [video for video in videos if level in video.get("levels", [])]
    if not matched:
        matched = videos

    keyword = title or theme or "conversation"
    suffix = "English lesson" if lang == "en" else "lección de español"
    search_url = "https://www.youtube.com/results?search_query=" + quote_plus(f"{keyword} {suffix}")
    return {"videos": matched[:3], "search_url": search_url}

@app.post("/api/flashcards")
def add_flashcard(req: FlashcardCreateRequest):
    _require_lang(req.lang)
    _require_level(req.level)
    if not req.term.strip() or not req.translation.strip():
        raise HTTPException(status_code=400, detail="Termo e tradução são obrigatórios.")
    created = save_flashcard(req.lang, req.level, req.term, req.translation, req.context_title)
    return {"ok": True, "created": created}

@app.get("/api/flashcards/{lang}")
def list_flashcards(lang: str):
    _require_lang(lang)
    return {"cards": get_flashcards(lang)}

@app.put("/api/flashcards/{card_id}")
def edit_flashcard(card_id: int, req: FlashcardUpdateRequest):
    if not req.term.strip() or not req.translation.strip():
        raise HTTPException(status_code=400, detail="Termo e tradução são obrigatórios.")
    if req.level is not None:
        _require_level(req.level)
    try:
        updated = update_flashcard(card_id, req.term, req.translation, req.context_title, req.level)
    except ValueError as error:
        if str(error) == "TERMO_DUPLICADO":
            raise HTTPException(status_code=409, detail="Já existe um flashcard com esse termo neste idioma.")
        raise HTTPException(status_code=400, detail=str(error))
    if updated is None:
        raise HTTPException(status_code=404, detail="Flashcard não encontrado.")
    return {"ok": True, "card": updated}

@app.post("/api/flashcards/{card_id}/master")
def master_flashcard(card_id: int):
    if not increment_flashcard(card_id):
        raise HTTPException(status_code=404, detail="Flashcard não encontrado.")
    return {"ok": True}

@app.post("/api/flashcards/{card_id}/grade")
def grade_flashcard_route(card_id: int, req: FlashcardGradeRequest):
    if req.grade not in {"again", "hard", "good"}:
        raise HTTPException(status_code=400, detail="grade deve ser 'again', 'hard' ou 'good'")
    if not grade_flashcard(card_id, req.grade):
        raise HTTPException(status_code=404, detail="Flashcard não encontrado.")
    return {"ok": True}

@app.delete("/api/flashcards/{card_id}")
def remove_flashcard(card_id: int):
    if not delete_flashcard(card_id):
        raise HTTPException(status_code=404, detail="Flashcard não encontrado.")
    return {"ok": True}

@app.get("/api/stats")
def fetch_stats():
    return get_stats()

# --- Modo Professor ---
def _lesson_payload(module_id: int) -> dict:
    snapshot = get_lesson_snapshot(module_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")
    module = snapshot["module"]
    board = snapshot["board"]
    return {
        "module": module,
        "board": sanitize_board(board) if board else None,
        "progress": snapshot["progress"],
        "completed": module.get("status") == "completed",
        "xp": get_student_progress(module["language"])["xp"],
    }

def _ensure_lesson_board(module: dict) -> dict:
    board = get_lesson_board(module["id"])
    errors = validate_board(board, module["language"]) if board else ["board ausente"]
    if not errors:
        return board
    had_board = board is not None
    static_board = get_static_lesson_board(module)
    if static_board and not validate_board(static_board, module["language"]):
        board = static_board
    else:
        board = generate_lesson_board(module).model_dump()
    save_lesson_board(module["id"], board)
    if had_board:
        update_module_progress(
            module["id"],
            score=0,
            mastered_concepts=[],
            activity_index=0,
            activity_results=[],
        )
    return board

def _results_map(results: list[dict]) -> dict[int, dict]:
    mapping = {}
    for item in results or []:
        if not isinstance(item, dict):
            continue
        try:
            mapping[int(item.get("index"))] = item
        except (TypeError, ValueError):
            continue
    return mapping

def _compute_score(results: list[dict], total: int) -> int:
    if total <= 0:
        return 0
    correct = sum(1 for item in results if item.get("status") == "correct")
    return max(0, min(100, round(100 * correct / total)))

def _is_lesson_complete(results: list[dict], total: int) -> bool:
    if total <= 0:
        return False
    answered = {
        int(item.get("index"))
        for item in results
        if isinstance(item, dict) and item.get("status") in ("correct", "revealed")
    }
    return all(index in answered for index in range(total))

def _mastered_from_results(results: list[dict]) -> list[str]:
    return [
        f"activity_{int(item.get('index')) + 1}"
        for item in results
        if item.get("status") == "correct"
    ]

def _record_result(results: list[dict], index: int, status: str, answer: str) -> list[dict]:
    updated = [dict(item) for item in results if isinstance(item, dict)]
    entry = _results_map(updated).get(index)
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

def _persist_lesson_state(module: dict, board: dict, results: list[dict], activity_index: int) -> dict:
    total = len(board.get("activities") or [])
    score = _compute_score(results, total)
    completed = _is_lesson_complete(results, total)
    status = "completed" if completed else "in_progress"
    xp_before = max(0, min(100, int(module.get("xp_awarded") or 0)))
    xp_target = min(100, round(80 * score / 100) + (20 if completed else 0))
    xp_awarded_total = max(xp_before, xp_target)
    xp_earned = max(0, xp_awarded_total - xp_before)
    next_index = total if completed else max(0, min(int(activity_index), max(total - 1, 0)))
    updated = update_module_progress(
        module["id"],
        score=score,
        mastered_concepts=_mastered_from_results(results),
        status=status,
        xp_awarded=xp_awarded_total,
        activity_index=next_index,
        activity_results=results,
    )
    next_module = unlock_next_module(module["id"]) if completed else None
    xp_total = (
        add_xp(module["language"], xp_earned)
        if xp_earned
        else get_student_progress(module["language"])["xp"]
    )
    return {
        "module": updated,
        "completed": completed,
        "xp_earned": xp_earned,
        "xp_total": xp_total,
        "next_module": next_module,
    }

@app.get("/api/curriculum/{lang}")
def get_curriculum_route(lang: str):
    if lang not in LANGUAGES:
        raise HTTPException(status_code=404, detail="Idioma não suportado.")
    maybe_inject_remedials(lang)
    return get_curriculum(lang)

@app.get("/api/lessons/{module_id}")
def get_lesson_route(module_id: int):
    module = get_module(module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")
    return _lesson_payload(module_id)

@app.post("/api/lessons/{module_id}/start")
def start_lesson_route(module_id: int):
    module = get_module(module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")
    if module["status"] == "completed":
        return _lesson_payload(module_id)
    try:
        module = set_module_in_progress(module_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    try:
        _ensure_lesson_board(module)
    except (ValueError, ValidationError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Não foi possível gerar a aula agora: {error}",
        )

    return _lesson_payload(module_id)

def _require_active_lesson(module: dict):
    if module["status"] == "locked":
        raise HTTPException(status_code=400, detail="Esta aula ainda está bloqueada.")
    if module["status"] == "completed":
        raise HTTPException(
            status_code=400,
            detail="Esta aula já foi concluída. Use 'Refazer' para praticar novamente.",
        )

def _activity_at(board: dict, index: int) -> dict:
    activities = board.get("activities") or []
    if index < 0 or index >= len(activities):
        raise HTTPException(status_code=400, detail="Atividade inválida.")
    activity = activities[index]
    if not isinstance(activity, dict):
        raise HTTPException(status_code=400, detail="Atividade inválida.")
    return activity

@app.post("/api/lessons/{module_id}/check")
def check_activity_route(module_id: int, req: LessonCheckRequest):
    module = get_module(module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")
    _require_active_lesson(module)
    try:
        board = _ensure_lesson_board(module)
    except (ValueError, ValidationError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Não foi possível preparar a aula agora: {error}",
        )
    activity = _activity_at(board, req.activity_index)
    answer = req.answer.strip()
    if not answer:
        raise HTTPException(status_code=400, detail="Escreva uma resposta antes de enviar.")

    correct = evaluate_activity(activity, answer)
    judge_feedback = ""
    judge_used = False
    if not correct and activity.get("kind") == "translate":
        module_key = f"{module['language']}:{module.get('order_index')}"
        answer_norm = normalize_answer(answer)
        cached_judgement = get_lesson_judgement(module_key, req.activity_index, answer_norm)
        try:
            if cached_judgement is None:
                judgement = judge_lesson_answer(activity, answer, module["language"], module["level"])
                cached_judgement = judgement.model_dump()
                set_lesson_judgement(
                    module_key, req.activity_index, answer_norm,
                    bool(cached_judgement.get("equivalent")),
                    str(cached_judgement.get("corrected_sentence", "")),
                    str(cached_judgement.get("explanation_pt", "")),
                )
            judge_used = True
            correct = bool(cached_judgement.get("equivalent"))
            judge_feedback = str(cached_judgement.get("explanation_pt", "")) or ""
        except Exception:
            judge_used = False
            correct = False
    results = _record_result(
        module.get("activity_results") or [],
        req.activity_index,
        "correct" if correct else "wrong",
        answer,
    )
    if not correct:
        log_mistake(
            module["language"],
            module["level"],
            answer,
            True,
            activity.get("answer", ""),
            module["title"],
            activity.get("explanation_pt", "") or activity.get("hint_pt", ""),
        )
        maybe_inject_remedials(module["language"])

    state = _persist_lesson_state(
        module, board, results, module.get("activity_index", 0)
    )
    payload = _lesson_payload(module_id)
    payload.update(state)
    payload.update({
        "activity_index": req.activity_index,
        "correct": correct,
        "feedback": judge_feedback or activity_feedback(
            module["language"], correct, activity.get("answer", "")
        ),
        "answer": activity.get("answer", ""),
        "explanation_pt": activity.get("explanation_pt", ""),
        "judge_used": judge_used,
    })
    return payload

@app.post("/api/lessons/{module_id}/reveal")
def reveal_activity_route(module_id: int, req: LessonRevealRequest):
    module = get_module(module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")
    _require_active_lesson(module)
    try:
        board = _ensure_lesson_board(module)
    except (ValueError, ValidationError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Não foi possível preparar a aula agora: {error}",
        )
    activity = _activity_at(board, req.activity_index)
    results = _record_result(
        module.get("activity_results") or [],
        req.activity_index,
        "revealed",
        "",
    )
    state = _persist_lesson_state(
        module, board, results, module.get("activity_index", 0)
    )
    payload = _lesson_payload(module_id)
    payload.update(state)
    payload.update({
        "activity_index": req.activity_index,
        "answer": activity.get("answer", ""),
        "explanation_pt": activity.get("explanation_pt", ""),
    })
    return payload

@app.post("/api/lessons/{module_id}/advance")
def advance_activity_route(module_id: int, req: LessonAdvanceRequest):
    module = get_module(module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")
    if module["status"] == "completed":
        payload = _lesson_payload(module_id)
        payload["completed"] = True
        payload["activity_index"] = payload.get("progress", {}).get("total", 0)
        payload["xp_earned"] = 0
        payload["xp_total"] = get_student_progress(module["language"])["xp"]
        return payload
    _require_active_lesson(module)
    try:
        board = _ensure_lesson_board(module)
    except (ValueError, ValidationError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Não foi possível preparar a aula agora: {error}",
        )
    activities = board.get("activities") or []
    total = len(activities)
    if req.activity_index != int(module.get("activity_index") or 0):
        raise HTTPException(status_code=400, detail="Esta não é a atividade atual.")
    entry = _results_map(module.get("activity_results") or []).get(req.activity_index)
    if entry is None or entry.get("status") not in ("correct", "revealed"):
        raise HTTPException(
            status_code=400,
            detail="Resolva ou revele a atividade antes de avançar.",
        )

    state = _persist_lesson_state(
        module, board, module.get("activity_results") or [], req.activity_index + 1
    )
    payload = _lesson_payload(module_id)
    payload.update(state)
    payload["activity_index"] = min(req.activity_index + 1, total)
    return payload

@app.get("/api/lessons/{module_id}/activity/{index}/audio")
def lesson_activity_audio_route(module_id: int, index: int):
    module = get_module(module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")
    board = get_lesson_board(module_id)
    if not board:
        raise HTTPException(status_code=404, detail="Aula ainda não iniciada.")
    activity = _activity_at(board, index)
    text = (
        activity.get("audio_text")
        or activity.get("prompt")
        or activity.get("answer")
        or ""
    ).strip()
    if not text:
        raise HTTPException(status_code=400, detail="Esta atividade não tem áudio.")
    audio_b64 = synthesize_base64_wav(text, module["language"], module["level"])
    return {"audio_base64": audio_b64}

@app.post("/api/lessons/{module_id}/regenerate")
def regenerate_lesson_route(module_id: int):
    module = get_module(module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")
    if module["status"] == "locked":
        raise HTTPException(status_code=400, detail="Esta aula ainda está bloqueada.")
    try:
        board = generate_lesson_board(module).model_dump()
    except (ValueError, ValidationError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Não foi possível gerar a aula agora: {error}",
        )
    save_lesson_board(module_id, board)
    update_module_progress(
        module_id,
        score=0,
        mastered_concepts=[],
        status="in_progress",
        activity_index=0,
        activity_results=[],
    )
    return _lesson_payload(module_id)

@app.post("/api/lessons/{module_id}/reset")
def reset_lesson_route(module_id: int):
    try:
        reset_lesson(module_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return _lesson_payload(module_id)

# --- Memória ---
@app.get("/api/memory/{lang}")
def get_memory_route(lang: str):
    if lang not in LANGUAGES:
        raise HTTPException(status_code=404, detail="Idioma não suportado.")
    ctx = get_session_context(lang)
    return {"summary": ctx.get("summary", ""), "items": get_memories(lang)}

@app.post("/api/memory/{lang}/refresh")
def refresh_memory_route(lang: str):
    if lang not in LANGUAGES:
        raise HTTPException(status_code=404, detail="Idioma não suportado.")
    history = get_chat_history(lang, limit=20)
    if history:
        update_long_term_memory(
            lang,
            [{"role": m["role"], "content": m["content"]} for m in history],
        )
    ctx = get_session_context(lang)
    return {"summary": ctx.get("summary", ""), "items": get_memories(lang)}

@app.delete("/api/memory/{lang}/{memory_id}")
def delete_memory_route(lang: str, memory_id: int):
    if lang not in LANGUAGES:
        raise HTTPException(status_code=404, detail="Idioma não suportado.")
    if not delete_memory(lang, memory_id):
        raise HTTPException(status_code=404, detail="Memória não encontrada.")
    return {"ok": True}

@app.delete("/api/memory/{lang}")
def clear_memory_route(lang: str):
    if lang not in LANGUAGES:
        raise HTTPException(status_code=404, detail="Idioma não suportado.")
    clear_memories(lang)
    update_session_summary(lang, "")
    return {"ok": True}
