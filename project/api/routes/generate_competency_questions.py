from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_competency_questions_service
from app.features.generate_competency_questions.schemas import GenerateCompetencyQuestionsJobResponse
from app.features.generate_competency_questions.service import GenerateCompetencyQuestionsService


router = APIRouter(
    prefix="/api/generate_competency_questions",
    tags=["generate_competency_questions"],
)


@router.get("/jobs/{job_id}", response_model=GenerateCompetencyQuestionsJobResponse)
def get_generate_competency_questions_job_route(
    job_id: str,
    service: GenerateCompetencyQuestionsService = Depends(get_generate_competency_questions_service),
) -> GenerateCompetencyQuestionsJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Competency questions job '{job_id}' was not found.",
        )
    return job
