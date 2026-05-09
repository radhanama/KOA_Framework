from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_user_information_needs_service
from app.features.user_information_needs.schemas import (
    ClarificationCommitmentCreateRequest,
    ProviderOption,
    SessionCreateRequest,
    SessionCreateResponse,
    SessionReadResponse,
)
from app.features.user_information_needs.service import UserInformationNeedsService


router = APIRouter(prefix="/api/user_information_needs", tags=["user_information_needs"])


@router.get("/providers", response_model=list[ProviderOption])
def list_providers() -> list[ProviderOption]:
    return [
        ProviderOption(id="gemini", label="Gemini"),
        ProviderOption(id="openai", label="OpenAI"),
        ProviderOption(id="anthropic", label="Anthropic"),
        ProviderOption(id="ollama", label="Ollama"),
    ]


@router.post("/session", response_model=SessionCreateResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: SessionCreateRequest,
    service: UserInformationNeedsService = Depends(get_user_information_needs_service),
) -> SessionCreateResponse:
    return service.create_session(payload)


@router.get("/session/{session_id}", response_model=SessionReadResponse)
def read_session(
    session_id: str,
    service: UserInformationNeedsService = Depends(get_user_information_needs_service),
) -> SessionReadResponse:
    session = service.get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' was not found.",
        )
    return session


@router.post("/session/clarifications", response_model=SessionReadResponse)
def save_clarification_commitment(
    payload: ClarificationCommitmentCreateRequest,
    service: UserInformationNeedsService = Depends(get_user_information_needs_service),
) -> SessionReadResponse:
    try:
        return service.save_clarification_commitment(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
