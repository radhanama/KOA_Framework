from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import (
    get_generate_answers_job,
    get_generate_answers_service,
)
from app.features.generate_answers.schemas import (
    AskAnswersRequest,
    AskAnswersResponse,
    ComparativeAnswerResponse,
    CompareAnswersRequest,
    GenerateAnswersJobResponse,
    GenerateAnswersRequest,
    PresetQuestionSetArtifact,
    RunComparativeQuestionSetResponse,
)
from app.features.generate_answers.service import GenerateAnswersService
from app.workflows.jobs.generate_answers_job import GenerateAnswersJob


router = APIRouter(prefix="/api/generate_answers", tags=["generate_answers"])


@router.post("/jobs", response_model=GenerateAnswersJobResponse, status_code=status.HTTP_201_CREATED)
def start_generate_answers(
    payload: GenerateAnswersRequest,
    job: GenerateAnswersJob = Depends(get_generate_answers_job),
) -> GenerateAnswersJobResponse:
    try:
        return job.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=GenerateAnswersJobResponse)
def get_generate_answers_job_route(
    job_id: str,
    service: GenerateAnswersService = Depends(get_generate_answers_service),
) -> GenerateAnswersJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Answers job '{job_id}' was not found.",
        )
    return job


@router.post("/jobs/{job_id}/ask", response_model=AskAnswersResponse)
def ask_answers_question(
    job_id: str,
    payload: AskAnswersRequest,
    service: GenerateAnswersService = Depends(get_generate_answers_service),
) -> AskAnswersResponse:
    try:
        return service.ask_question(job_id=job_id, question=payload.question)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.post("/jobs/{job_id}/compare", response_model=ComparativeAnswerResponse)
def compare_answers_question(
    job_id: str,
    payload: CompareAnswersRequest,
    service: GenerateAnswersService = Depends(get_generate_answers_service),
) -> ComparativeAnswerResponse:
    try:
        return service.compare_question(job_id=job_id, payload=payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/comparative-question-set", response_model=PresetQuestionSetArtifact)
def get_comparative_question_set(
    service: GenerateAnswersService = Depends(get_generate_answers_service),
) -> PresetQuestionSetArtifact:
    return service.get_comparative_question_set()


@router.post("/jobs/{job_id}/compare/preset", response_model=RunComparativeQuestionSetResponse)
def run_comparative_question_set(
    job_id: str,
    service: GenerateAnswersService = Depends(get_generate_answers_service),
) -> RunComparativeQuestionSetResponse:
    try:
        return service.run_comparative_question_set(job_id=job_id)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
