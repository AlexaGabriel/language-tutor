"""HTTP de flashcards: traduz erros de domínio para status codes."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.modules.flashcards.service import FlashcardService
from app.shared.errors import (
    DuplicateFlashcardError,
    NotFoundError,
    ValidationAppError,
)
from app.tutor_engine import LANGUAGES, LEVEL_CONFIGS

router = APIRouter(prefix="/api/flashcards", tags=["flashcards"])


class FlashcardCreateRequest(BaseModel):
    lang: str
    level: str
    term: str
    translation: str
    context_title: str = ""


class FlashcardUpdateRequest(BaseModel):
    term: str
    translation: str
    context_title: str = ""
    level: str | None = None


class FlashcardGradeRequest(BaseModel):
    grade: str


def get_flashcard_service(request: Request) -> FlashcardService:
    container = getattr(request.app.state, "container", None)
    if container is not None:
        return container.flashcards
    return FlashcardService()


def _require_lang(lang: str) -> str:
    if lang not in LANGUAGES:
        raise HTTPException(status_code=400, detail="Idioma não suportado.")
    return lang


def _require_level(level: str) -> str:
    if level not in LEVEL_CONFIGS:
        raise HTTPException(status_code=400, detail="Nível inválido.")
    return level


@router.post("")
def add_flashcard(req: FlashcardCreateRequest, service: FlashcardService = Depends(get_flashcard_service)):
    _require_lang(req.lang)
    _require_level(req.level)
    try:
        created = service.create(req.lang, req.level, req.term, req.translation, req.context_title)
    except ValidationAppError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {"ok": True, "created": created}


@router.get("/{lang}")
def list_flashcards(lang: str, service: FlashcardService = Depends(get_flashcard_service)):
    _require_lang(lang)
    return {"cards": service.list(lang)}


@router.put("/{card_id}")
def edit_flashcard(card_id: int, req: FlashcardUpdateRequest,
                   service: FlashcardService = Depends(get_flashcard_service)):
    if req.level is not None:
        _require_level(req.level)
    try:
        updated = service.update(card_id, req.term, req.translation, req.context_title, req.level)
    except DuplicateFlashcardError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValidationAppError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {"ok": True, "card": updated}


@router.post("/{card_id}/master")
def master_flashcard(card_id: int, service: FlashcardService = Depends(get_flashcard_service)):
    try:
        service.master(card_id)
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    return {"ok": True}


@router.post("/{card_id}/grade")
def grade_flashcard_route(card_id: int, req: FlashcardGradeRequest,
                          service: FlashcardService = Depends(get_flashcard_service)):
    try:
        service.grade(card_id, req.grade)
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValidationAppError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {"ok": True}


@router.delete("/{card_id}")
def remove_flashcard(card_id: int, service: FlashcardService = Depends(get_flashcard_service)):
    try:
        service.delete(card_id)
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    return {"ok": True}
