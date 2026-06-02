from fastapi import APIRouter, HTTPException, status

from app.features.generate_competency_questions import service as generate_competency_questions_service
from app.features.generate_competency_questions.schemas import GenerateCompetencyQuestionsJobResponse


router = APIRouter(
    prefix="/api/generate_competency_questions",
    tags=["generate_competency_questions"],
)


@router.get("/jobs/{job_id}", response_model=GenerateCompetencyQuestionsJobResponse)
def get_generate_competency_questions_job_route(job_id: str) -> GenerateCompetencyQuestionsJobResponse:
    job = generate_competency_questions_service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Competency questions job '{job_id}' was not found.",
        )
    return job
