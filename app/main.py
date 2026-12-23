import os
import json
import tempfile
import threading
import random
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote_plus
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ValidationError

from app.shared.errors import OllamaServiceError

from app import database as _database
from app.bootstrap import build_container
from app.config import get_settings
from app.database import (
    init_db, get_level, set_level, log_mistake,
    get_review_items, increment_review, get_stats,
    get_static_lesson_board, get_lesson_judgement, set_lesson_judgement,
    get_session_context, update_session_scenario, save_chat_message,
    get_chat_history, clear_chat_history, update_session_summary,
    get_curriculum, get_module, set_module_in_progress,
    get_lesson_snapshot, get_lesson_board, save_lesson_board,
    update_module_progress, unlock_next_module, persist_lesson_progress,
    reset_lesson, add_xp, get_student_progress, maybe_inject_remedials,
    get_memories, delete_memory, clear_memories,
    record_study_event, get_today_dashboard, delete_lesson_judgements,
)
from app.tutor_engine import (
    LANGUAGES, LEVEL_CONFIGS, SCENARIOS, synthesize_base64_wav,
    transcribe_audio_file, generate_tutor_turn,
    generate_reading_exercise, evaluate_reading_answer,
    translate_term_detailed, translate_text_detailed,
    update_long_term_memory, extract_and_store_memories,
    generate_lesson_board, validate_board, sanitize_board,
    evaluate_activity, activity_feedback, judge_lesson_answer, normalize_answer,
    generate_translation_exercise, evaluate_translation,
    generate_writing_prompt, evaluate_writing,
)
from app.modules.flashcards.api import router as flashcards_router
from app.modules.placement.api import router as placement_router
from app.modules.lessons.domain import (
    record_result as _record_result,
    results_map as _results_map,
)  # noqa: F401
from app.platform.ai.client import ollama_status
from app.platform.audio.adapters import voices_available

settings = get_settings()
container = build_container(settings)
_database.DB_PATH = str(settings.db_path)  # camada legada de persistência lê este global


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Personal AI Language Tutor", lifespan=lifespan)
app.state.container = container


@app.exception_handler(OllamaServiceError)
async def ollama_service_handler(_request, exc: OllamaServiceError):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.middleware("http")
async def no_cache_shell_and_assets(request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


STATIC_DIR = settings.static_dir
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.include_router(flashcards_router)
app.include_router(placement_router)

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

class TranslationGenerateRequest(BaseModel):
    lang: str
    direction: str = "to_pt"
    topic: str = ""

class TranslationCheckRequest(BaseModel):
    lang: str
    direction: str = "to_pt"
    source_text: str
    user_translation: str

class WritingPromptRequest(BaseModel):
    lang: str
    topic: str = ""

class WritingCheckRequest(BaseModel):
    lang: str
    topic: str = ""
    text: str

class TTSRequest(BaseModel):
    lang: str
    text: str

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

def _require_lang(lang: str) -> str:
    if lang not in LANGUAGES:
        raise HTTPException(status_code=400, detail="Idioma não suportado.")
    return lang


def _require_level(level: str) -> str:
    if level not in LEVEL_CONFIGS:
        raise HTTPException(status_code=400, detail="Nível inválido.")
    return level


def _require_direction(direction: str) -> str:
    if direction not in ("to_pt", "to_target"):
        raise HTTPException(status_code=400, detail="Direção inválida.")
    return direction


def _run_ai(action: str, fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ValidationError as error:
        raise OllamaServiceError(
            f"O modelo não retornou uma resposta válida para {action}. Tente novamente."
        ) from error

# --- Rotas ---
@app.get("/")
def serve_home():
    return FileResponse(str(STATIC_DIR / "index.html"))

@app.get("/api/health")
def health():
    ollama = ollama_status()
    voices = voices_available()
    ok = bool(ollama.get("model_available"))
    return {
        "status": "ok" if ok else "degraded",
        "ollama": ollama,
        "audio": {
            "voices": voices,
            "tts_ready": any(voices.values()),
        },
    }

@app.get("/api/init/{lang}")
def init_session(lang: str):
    _require_lang(lang)
    level = get_level(lang)
    ctx = get_session_context(lang)
    scenario = ctx.get("scenario", "daily")
    history = get_chat_history(lang, limit=25)

    if not history:
        scenario_data = SCENARIOS.get(scenario, SCENARIOS["daily"])
        options = scenario_data[f"{lang}_init"].get(level) or scenario_data[f"{lang}_init"]["B1"]
        initial_msg = random.choice(options) if isinstance(options, list) else options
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
    tutor_resp = _run_ai("a conversa", generate_tutor_turn, lang, level, db_history, user_text)
    corr_dict = tutor_resp.model_dump()

    save_chat_message(lang, scenario, "user", user_text)
    save_chat_message(lang, scenario, "assistant", tutor_resp.spoken_reply, corr_dict)
    log_mistake(
        lang, level, user_text,
        tutor_resp.has_error, tutor_resp.corrected_sentence,
        tutor_resp.grammar_topic, tutor_resp.explanation_pt
    )
    maybe_inject_remedials(lang)
    record_study_event(lang, "chat_turn")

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
    _require_lang(lang)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        tmp.write(await audio.read())
        tmp_path = tmp.name

    try:
        transcribed = transcribe_audio_file(tmp_path, lang)
    except Exception as error:  # noqa: BLE001 - Whisper ausente/erro de áudio vira 503 amigável
        raise HTTPException(
            status_code=503,
            detail=f"Transcrição indisponível no momento: {error}",
        )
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
    reading = _run_ai("a leitura", generate_reading_exercise, req.lang, level, req.topic)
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
    tutor_resp = _run_ai(
        "a avaliação de leitura",
        evaluate_reading_answer,
        req.lang, level, req.passage_text, req.question, req.answer,
    )
    log_mistake(
        req.lang, level, req.answer,
        tutor_resp.has_error, tutor_resp.corrected_sentence,
        tutor_resp.grammar_topic, tutor_resp.explanation_pt
    )
    maybe_inject_remedials(req.lang)
    record_study_event(req.lang, "reading_answered")
    audio_b64 = synthesize_base64_wav(tutor_resp.spoken_reply, req.lang, level)
    return {
        "tutor": tutor_resp.model_dump(),
        "audio_base64": audio_b64
    }

@app.post("/api/translation/generate")
def create_translation_exercise(req: TranslationGenerateRequest):
    _require_lang(req.lang)
    _require_direction(req.direction)
    level = get_level(req.lang)
    exercise = _run_ai(
        "a geração de tradução",
        generate_translation_exercise,
        req.lang, level, req.direction, req.topic,
    )
    return {
        "level": level,
        "direction": req.direction,
        "exercise": exercise.model_dump(),
    }

@app.post("/api/translation/check")
def check_translation(req: TranslationCheckRequest):
    _require_lang(req.lang)
    _require_direction(req.direction)
    if not req.source_text.strip():
        raise HTTPException(status_code=400, detail="Texto-fonte vazio.")
    if not req.user_translation.strip():
        raise HTTPException(status_code=400, detail="Escreva sua tradução primeiro.")
    if len(req.source_text) > 1200:
        raise HTTPException(
            status_code=400,
            detail="Texto-fonte muito longo para avaliação (máximo 1200 caracteres).",
        )
    if len(req.user_translation) > 1200:
        raise HTTPException(
            status_code=400,
            detail="Tradução muito longa para avaliação (máximo 1200 caracteres).",
        )
    level = get_level(req.lang)
    evaluation = _run_ai(
        "a avaliação de tradução",
        evaluate_translation,
        req.lang, level, req.direction, req.source_text, req.user_translation,
    )
    if not evaluation.equivalent:
        log_mistake(
            req.lang, level, req.user_translation.strip(),
            True, evaluation.corrected_translation,
            evaluation.grammar_topic, evaluation.explanation_pt,
        )
        maybe_inject_remedials(req.lang)
    xp = 5 if evaluation.equivalent else 0
    if xp:
        add_xp(req.lang, xp)
    record_study_event(req.lang, "translation_checked", xp_delta=xp)
    return {
        "level": level,
        "direction": req.direction,
        "evaluation": evaluation.model_dump(),
    }

@app.post("/api/writing/prompt")
def create_writing_prompt(req: WritingPromptRequest):
    _require_lang(req.lang)
    if len(req.topic.strip()) > 120:
        raise HTTPException(
            status_code=400,
            detail="Tema muito longo (máximo 120 caracteres).",
        )
    level = get_level(req.lang)
    writing_prompt = _run_ai(
        "o tema de escrita", generate_writing_prompt, req.lang, level, req.topic
    )
    return {
        "level": level,
        "prompt": writing_prompt.model_dump(),
    }

@app.post("/api/writing/check")
def check_writing(req: WritingCheckRequest):
    _require_lang(req.lang)
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Escreva seu texto primeiro.")
    if len(req.topic.strip()) > 120:
        raise HTTPException(
            status_code=400,
            detail="Tema muito longo (máximo 120 caracteres).",
        )
    if len(req.text) > 4000:
        raise HTTPException(
            status_code=400,
            detail="Texto muito longo para avaliação (máximo 4000 caracteres).",
        )
    level = get_level(req.lang)
    evaluation = _run_ai(
        "a avaliação de escrita",
        evaluate_writing,
        req.lang, level, req.topic, req.text,
    )
    has_errors = bool(evaluation.corrections)
    if has_errors:
        correction = evaluation.corrections[0]
        log_mistake(
            req.lang, level,
            correction.original or req.text.strip(),
            True, correction.suggestion,
            evaluation.grammar_topic or "escrita",
            correction.explanation_pt,
        )
        maybe_inject_remedials(req.lang)
    xp = 0 if has_errors else 5
    if xp:
        add_xp(req.lang, xp)
    record_study_event(req.lang, "writing_checked", xp_delta=xp)
    return {
        "level": level,
        "evaluation": evaluation.model_dump(),
    }

@app.post("/api/tts")
def speak_custom_text(req: TTSRequest):
    _require_lang(req.lang)
    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Texto vazio para áudio.")
    if len(text) > 2000:
        raise HTTPException(
            status_code=400,
            detail="Texto muito longo para áudio (máximo 2000 caracteres).",
        )
    level = get_level(req.lang)
    audio_b64 = synthesize_base64_wav(text, req.lang, level)
    if not audio_b64:
        raise HTTPException(status_code=503, detail="Serviço de áudio indisponível no momento.")
    return {"audio_base64": audio_b64}

@app.get("/api/review/{lang}")
def get_reviews(lang: str):
    _require_lang(lang)
    return {"items": get_review_items(lang)}

@app.post("/api/review/{mistake_id}/done")
def mark_reviewed(mistake_id: int):
    if not increment_review(mistake_id):
        raise HTTPException(status_code=404, detail="Erro não encontrado.")
    return {"ok": True}

@app.post("/api/translate")
@app.post("/api/flashcards/translate")
def translate_flashcard_term(req: TranslateRequest):
    _require_lang(req.lang)
    if not req.term.strip():
        raise HTTPException(status_code=400, detail="Informe o termo para traduzir.")
    if len(req.term) > 1200:
        raise HTTPException(
            status_code=400,
            detail="Texto muito longo para tradução (máximo 1200 caracteres).",
        )
    level = get_level(req.lang)
    if req.mode == "text":
        result = _run_ai(
            "a tradução", translate_text_detailed, req.lang, req.term, level
        )
    else:
        result = _run_ai(
            "a tradução", translate_term_detailed,
            req.lang, req.term, req.context, level,
        )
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

# Rotas de flashcards: ver app.modules.flashcards.api (registrado no topo).

@app.get("/api/stats")
def fetch_stats():
    return get_stats()

@app.get("/api/today/{lang}")
def fetch_today(lang: str):
    _require_lang(lang)
    return get_today_dashboard(lang)

# --- Modo Professor ---
def _lesson_payload(module_id: int) -> dict:
    snapshot = get_lesson_snapshot(module_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Aula não encontrada.")
    module = snapshot["module"]
    board = snapshot["board"]
    progress = snapshot["progress"]
    activities = (board or {}).get("activities") or []
    for item in progress.get("activity_results") or []:
        if not isinstance(item, dict):
            continue
        try:
            index = int(item.get("index"))
        except (TypeError, ValueError):
            continue
        if 0 <= index < len(activities) and isinstance(activities[index], dict):
            activity = activities[index]
            item["correct_answer"] = activity.get("answer", "")
            item["explanation_pt"] = (
                activity.get("explanation_pt", "") or activity.get("hint_pt", "")
            )
    return {
        "module": module,
        "board": sanitize_board(board) if board else None,
        "progress": progress,
        "completed": module.get("status") == "completed",
        "xp": get_student_progress(module["language"])["xp"],
    }

def _lesson_module_key(module: dict) -> str:
    return f"{module['language']}:{module.get('order_index')}"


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
    delete_lesson_judgements(_lesson_module_key(module))
    if had_board:
        update_module_progress(
            module["id"],
            score=0,
            mastered_concepts=[],
            activity_index=0,
            activity_results=[],
        )
    return board

# _results_map/_compute_score/_is_lesson_complete/_mastered_from_results/_record_result
# vivem em app.modules.lessons.domain (importados no topo, nomes com underscore mantidos).

def _persist_lesson_state(module: dict, board: dict, results: list[dict], activity_index: int) -> dict:
    return persist_lesson_progress(module["id"], board, results, activity_index)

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
    except (ValueError, ValidationError, OllamaServiceError) as error:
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
    if req.activity_index != int(module.get("activity_index") or 0):
        raise HTTPException(status_code=400, detail="Esta não é a atividade atual.")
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
        module_key = _lesson_module_key(module)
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
    if req.activity_index != int(module.get("activity_index") or 0):
        raise HTTPException(status_code=400, detail="Esta não é a atividade atual.")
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
    if entry is None or entry.get("status") not in ("correct", "revealed", "wrong"):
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
    if module["status"] != "completed":
        current_index = int(module.get("activity_index") or 0)
        results = _results_map(module.get("activity_results") or [])
        if index != current_index and index not in results:
            raise HTTPException(status_code=400, detail="Atividade ainda não liberada.")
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
    if not audio_b64:
        raise HTTPException(status_code=503, detail="Serviço de áudio indisponível no momento.")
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
    except (ValueError, ValidationError, OllamaServiceError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Não foi possível preparar a aula agora: {error}",
        )
    save_lesson_board(module_id, board)
    delete_lesson_judgements(_lesson_module_key(module))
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


def create_app(app_settings=None):
    """Composition entrypoint.

    Compatibilidade: as rotas legadas ainda são registradas no módulo.
    O container é (re)construído e exposto em ``app.state.container``;
    módulos já migrados (ex.: flashcards) resolvem serviços a partir dele.
    """
    global container
    container = build_container(app_settings or settings)
    app.state.container = container
    return app
