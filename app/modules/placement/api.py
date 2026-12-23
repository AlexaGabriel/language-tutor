"""HTTP do teste de nível: traduz erros de domínio para status codes."""

from fastapi import APIRouter, Depends, HTTPException

from app.modules.placement.schemas import (
    PlacementAudioRequest,
    PlacementStartRequest,
    PlacementSubmitRequest,
)
from app.modules.placement.service import PlacementService
from app.shared.errors import NotFoundError, OllamaServiceError, ValidationAppError

router = APIRouter(prefix="/api/placement", tags=["placement"])


def get_placement_service() -> PlacementService:
    return PlacementService()


@router.post("/start")
def start_test(req: PlacementStartRequest, service: PlacementService = Depends(get_placement_service)):
    try:
        return service.start_test(req.lang)
    except ValidationAppError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/audio")
def placement_audio(req: PlacementAudioRequest, service: PlacementService = Depends(get_placement_service)):
    try:
        return service.question_audio(req.lang, req.attempt_id, req.question_id)
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValidationAppError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except OllamaServiceError as error:
        raise HTTPException(status_code=503, detail=str(error))


@router.post("/submit")
def submit_test(req: PlacementSubmitRequest, service: PlacementService = Depends(get_placement_service)):
    try:
        return service.submit_test(req)
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValidationAppError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/history/{lang}")
def placement_history(lang: str, service: PlacementService = Depends(get_placement_service)):
    try:
        return {"attempts": service.history(lang)}
    except ValidationAppError as error:
        raise HTTPException(status_code=400, detail=str(error))
