from fastapi import APIRouter, HTTPException, status

from app.features.generate_answers import service as generate_answers_service
from app.features.generate_answers.schemas import (
    AskAnswersRequest,
    AskAnswersResponse,
    ComparativeAnswerResponse,
    CompareAnswersRequest,
    GenerateAnswersJobResponse,
    PresetQuestionSetArtifact,
    RunComparativeQuestionSetResponse,
)


router = APIRouter(prefix="/api/generate_answers", tags=["generate_answers"])


@router.get("/jobs/{job_id}", response_model=GenerateAnswersJobResponse)
def get_generate_answers_job_route(job_id: str) -> GenerateAnswersJobResponse:
    job = generate_answers_service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Answers job '{job_id}' was not found.",
        )
    return job


@router.post("/jobs/{job_id}/ask", response_model=AskAnswersResponse)
def ask_answers_question(job_id: str, payload: AskAnswersRequest) -> AskAnswersResponse:
    try:
        return generate_answers_service.ask_question(job_id=job_id, question=payload.question)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.post("/jobs/{job_id}/compare", response_model=ComparativeAnswerResponse)
def compare_answers_question(job_id: str, payload: CompareAnswersRequest) -> ComparativeAnswerResponse:
    try:
        return generate_answers_service.compare_question(job_id=job_id, payload=payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/comparative-question-set", response_model=PresetQuestionSetArtifact)
def get_comparative_question_set() -> PresetQuestionSetArtifact:
    return generate_answers_service.get_comparative_question_set()


@router.post("/jobs/{job_id}/compare/preset", response_model=RunComparativeQuestionSetResponse)
def run_comparative_question_set(job_id: str) -> RunComparativeQuestionSetResponse:
    try:
        return generate_answers_service.run_comparative_question_set(job_id=job_id)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
