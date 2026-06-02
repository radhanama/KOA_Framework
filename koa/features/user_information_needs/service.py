from datetime import datetime, timezone
from uuid import uuid4

from koa.features.user_information_needs.schemas import (
    ClarificationCommitment,
    ClarificationCommitmentCreateRequest,
    SessionCreateRequest,
    SessionCreateResponse,
    SessionReadResponse,
    SessionRecord,
)
from koa.features.user_information_needs.storage import InMemoryUserInformationNeedsStorage


class UserInformationNeedsService:
    def __init__(self, storage: InMemoryUserInformationNeedsStorage) -> None:
        self.storage = storage

    def create_session(self, payload: SessionCreateRequest) -> SessionCreateResponse:
        created_at = datetime.now(timezone.utc)
        session = SessionRecord(
            session_id=str(uuid4()),
            provider=payload.provider,
            llm_model=payload.llm_model.strip() if payload.llm_model else None,
            user_information_needs=payload.user_information_needs.strip(),
            decision_policies=payload.decision_policies.strip() if payload.decision_policies else None,
            case_name=payload.case_name.strip() if payload.case_name else None,
            api_key=payload.api_key.strip(),
            allow_user_clarifications=payload.allow_user_clarifications,
            created_at=created_at,
        )
        self.storage.save(session)
        return SessionCreateResponse(
            session_id=session.session_id,
            provider=session.provider,
            llm_model=session.llm_model,
            case_name=session.case_name,
            user_information_needs_preview=session.user_information_needs[:120],
            decision_policies=session.decision_policies,
            has_api_key=session.has_api_key,
            allow_user_clarifications=session.allow_user_clarifications,
            created_at=session.created_at,
            clarification_commitments=session.clarification_commitments,
        )

    def get_session(self, session_id: str) -> SessionReadResponse | None:
        session = self.storage.get(session_id)
        if session is None:
            return None
        return self._to_read_response(session)

    def get_internal_session(self, session_id: str) -> SessionRecord | None:
        return self.storage.get(session_id)

    def save_clarification_commitment(
        self,
        payload: ClarificationCommitmentCreateRequest,
    ) -> SessionReadResponse:
        session = self.storage.get(payload.session_id)
        if session is None:
            raise ValueError(f"Session '{payload.session_id}' was not found.")
        commitment = ClarificationCommitment(
            commitment_id=str(uuid4()),
            category=payload.category,
            question=payload.question,
            selected_option=payload.selected_option.strip(),
            rationale=payload.rationale.strip() if payload.rationale else None,
            source_stage=payload.source_stage,
            policy_key=payload.policy_key.strip() if payload.policy_key else None,
            formal_rule=payload.formal_rule.strip() if payload.formal_rule else None,
            affected_stages=list(payload.affected_stages),
            expected_after_state=payload.expected_after_state.strip()
            if payload.expected_after_state
            else None,
            created_at=datetime.now(timezone.utc),
        )
        updated_session = session.model_copy(
            update={
                "clarification_commitments": [
                    *session.clarification_commitments,
                    commitment,
                ]
            }
        )
        self.storage.save(updated_session)
        return self._to_read_response(updated_session)

    def _to_read_response(self, session: SessionRecord) -> SessionReadResponse:
        return SessionReadResponse(
            session_id=session.session_id,
            provider=session.provider,
            llm_model=session.llm_model,
            user_information_needs=session.user_information_needs,
            decision_policies=session.decision_policies,
            case_name=session.case_name,
            has_api_key=session.has_api_key,
            allow_user_clarifications=session.allow_user_clarifications,
            created_at=session.created_at,
            clarification_commitments=session.clarification_commitments,
        )
