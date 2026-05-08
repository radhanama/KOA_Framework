from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_execute_onboarding_service
from app.features.execute_onboarding.schemas import (
    OnboardingContractDetailResponse,
    OnboardingJobResponse,
    OnboardingRequest,
)
from app.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from app.features.execute_onboarding.service import ExecuteOnboardingService


router = APIRouter(prefix="/api/execute_onboarding", tags=["execute_onboarding"])


@router.post("/jobs", response_model=OnboardingJobResponse, status_code=status.HTTP_201_CREATED)
def start_onboarding(
    payload: OnboardingRequest,
    service: ExecuteOnboardingService = Depends(get_execute_onboarding_service),
) -> OnboardingJobResponse:
    try:
        return service.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=OnboardingJobResponse)
def get_onboarding_job(
    job_id: str,
    service: ExecuteOnboardingService = Depends(get_execute_onboarding_service),
) -> OnboardingJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Onboarding job '{job_id}' was not found.",
        )
    return job


@router.get("/jobs/{job_id}/contracts/{contract_id}", response_model=ContractModelArtifact)
def get_onboarding_contract(
    job_id: str,
    contract_id: str,
    service: ExecuteOnboardingService = Depends(get_execute_onboarding_service),
) -> ContractModelArtifact:
    contract = service.get_contract(job_id, contract_id)
    if contract is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Contract '{contract_id}' was not found for onboarding job '{job_id}'.",
        )
    return contract


@router.get(
    "/jobs/{job_id}/contracts/{contract_id}/detail",
    response_model=OnboardingContractDetailResponse,
)
def get_onboarding_contract_detail(
    job_id: str,
    contract_id: str,
    service: ExecuteOnboardingService = Depends(get_execute_onboarding_service),
) -> OnboardingContractDetailResponse:
    detail = service.get_contract_detail(job_id, contract_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Detailed contract '{contract_id}' was not found for onboarding job '{job_id}'.",
        )
    return detail
