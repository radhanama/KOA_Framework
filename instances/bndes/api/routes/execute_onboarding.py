from fastapi import APIRouter, HTTPException, status

from koa.features.execute_onboarding import service as execute_onboarding_service
from koa.features.execute_onboarding.schemas import (
    OnboardingContractDetailResponse,
    OnboardingJobResponse,
)
from koa.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact


router = APIRouter(prefix="/api/execute_onboarding", tags=["execute_onboarding"])


@router.get("/jobs/{job_id}", response_model=OnboardingJobResponse)
def get_onboarding_job(job_id: str) -> OnboardingJobResponse:
    result = execute_onboarding_service.get_job(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Onboarding job '{job_id}' was not found.",
        )
    return result


@router.get("/jobs/{job_id}/contracts/{contract_id}", response_model=ContractModelArtifact)
def get_onboarding_contract(job_id: str, contract_id: str) -> ContractModelArtifact:
    contract = execute_onboarding_service.get_contract(job_id, contract_id)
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
def get_onboarding_contract_detail(job_id: str, contract_id: str) -> OnboardingContractDetailResponse:
    from koa.factories import get_execute_onboarding_job
    detail = get_execute_onboarding_job().get_contract_detail(job_id, contract_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Detailed contract '{contract_id}' was not found for onboarding job '{job_id}'.",
        )
    return detail
