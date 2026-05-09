import json
from datetime import datetime, timezone
import unicodedata
from uuid import uuid4

from app.features.answer_enhancer.service import AnswerEnhancerService
from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.execute_onboarding.service import ExecuteOnboardingService
from app.features.generate_answers.schemas import (
    AskAnswersResponse,
    AnswerEvidenceArtifact,
    ComparativeAnswerResponse,
    CompareAnswersRequest,
    FrameworkAnswerArtifact,
    GenerateAnswersJobResponse,
    GenerateAnswersRequest,
    GeneratedAnswerArtifact,
    PresetQuestionSetArtifact,
    RetrievalOnlyAnswerArtifact,
    RunComparativeQuestionSetResponse,
)
from app.features.generate_competency_questions.service import GenerateCompetencyQuestionsService
from app.features.generate_semantic_ground.service import GenerateSemanticGroundService
from app.features.generate_semantic_bridge.service import GenerateSemanticBridgeService
from app.features.knowledge_base.service import KnowledgeBaseService
from app.features.user_information_needs.service import UserInformationNeedsService


class GenerateAnswersService:
    COMPARATIVE_QA_PRESET = PresetQuestionSetArtifact(
        set_id="information_vs_knowledge_bndes",
        title="Information vs knowledge comparison",
        description=(
            "Final questions designed to contrast a retrieval-only answer against the full "
            "semantic framework for the BNDES contract case."
        ),
        questions=[
            "Which contracts have high cybersecurity criticality?",
            "Which contracts involve privileged or administrative access to BNDES systems?",
            "Which contracts most strongly indicate access to sensitive or confidential information?",
            "Which contracts combine LGPD-related duties with operational service obligations?",
            "Which contracts allow subcontracting and why does that matter for cybersecurity risk?",
            "Which contracts provide explicit audit or inspection rights to BNDES?",
            "Which contracts support critical business or infrastructure operations?",
            "Which contracts create the strongest confidentiality obligations for the contractor?",
            "Which contracts present the highest combination of access, critical service support, and data exposure?",
            "Which contracts most clearly justify enhanced third-party risk review?",
            "Which contracts mention both penalties and service-level enforcement mechanisms?",
            "Which contracts indicate duties to protect personal data or regulated information?",
            "Which contracts suggest continuity or long-term technical support obligations that increase dependency risk?",
            "Which contracts most likely involve external personnel operating inside BNDES environments?",
            "Which contracts should be prioritized if we want to review cybersecurity clauses first?",
            "Which contracts show evidence of privileged support, maintenance, or administrative intervention?",
            "Which contracts create the strongest case for classifying the supplier as operationally critical?",
            "Which contracts are the best candidates for a high-criticality classification even if the text does not say that phrase explicitly?",
            "Which contracts expose the biggest uncertainty because the relevant cybersecurity criteria must be constructed rather than directly retrieved?",
            "Which contracts best illustrate the difference between retrieving clauses and constructing a grounded criticality judgment?",
        ],
    )

    def __init__(
        self,
        knowledge_base_service: KnowledgeBaseService,
        competency_questions_service: GenerateCompetencyQuestionsService,
        user_information_needs_service: UserInformationNeedsService,
        generate_semantic_bridge_service: GenerateSemanticBridgeService,
        answer_enhancer_service: AnswerEnhancerService,
        generate_semantic_ground_service: GenerateSemanticGroundService,
        execute_onboarding_service: ExecuteOnboardingService,
    ) -> None:
        self.knowledge_base_service = knowledge_base_service
        self.competency_questions_service = competency_questions_service
        self.user_information_needs_service = user_information_needs_service
        self.generate_semantic_bridge_service = generate_semantic_bridge_service
        self.answer_enhancer_service = answer_enhancer_service
        self.generate_semantic_ground_service = generate_semantic_ground_service
        self.execute_onboarding_service = execute_onboarding_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_answers")

    def start_job(self, payload: GenerateAnswersRequest) -> GenerateAnswersJobResponse:
        knowledge_base = self.knowledge_base_service.get_knowledge_base(payload.knowledge_base_id)
        if knowledge_base is None:
            raise ValueError(f"Knowledge base '{payload.knowledge_base_id}' was not found.")
        manifest = knowledge_base.manifest

        competency_job = self.competency_questions_service.get_job(payload.competency_questions_job_id)
        if competency_job is None:
            raise ValueError(
                f"Competency questions job '{payload.competency_questions_job_id}' was not found."
            )

        session = self.user_information_needs_service.get_session(payload.session_id)
        if session is None:
            raise ValueError(f"Session '{payload.session_id}' was not found.")

        internal_session = self.user_information_needs_service.get_internal_session(payload.session_id)
        bridge_job = self.generate_semantic_bridge_service.get_job(
            knowledge_base.manifest.semantic_bridge_job_id
        )
        if bridge_job is None:
            raise ValueError(
                f"Semantic bridge job '{knowledge_base.manifest.semantic_bridge_job_id}' was not found."
            )

        semantic_ground_job = (
            self.generate_semantic_ground_service.get_job(payload.semantic_ground_job_id)
            if payload.semantic_ground_job_id
            else None
        )

        answers = self._build_answers(
            questions=competency_job.questions,
            knowledge_base=knowledge_base,
            onboarding_job_id=manifest.onboarding_job_id,
            session_text=session.user_information_needs,
            semantic_ground_job=semantic_ground_job,
            formal_artifacts=[
                artifact
                for artifact in [
                    "generate_ontology_bootstrap" if payload.ontology_bootstrap_job_id else None,
                    "generate_ufo_projection" if payload.ufo_projection_job_id else None,
                    "generate_semantic_ground" if payload.semantic_ground_job_id else None,
                ]
                if artifact
            ],
        )

        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        answers_path = job_dir / "answers.json"
        enhancement_artifact_path = job_dir / "answer_enhancer.json"
        created_at = datetime.now(timezone.utc)

        llm_enhancement_requested = payload.use_llm_enhancer
        llm_enhancement_available = bool(internal_session and internal_session.has_api_key)
        llm_enhancement_applied = False
        llm_provider = None
        llm_model = None
        llm_notes: list[str] = []

        if llm_enhancement_requested:
            enhancement_result = self.answer_enhancer_service.enrich_answers(
                job_id=job_id,
                output_path=enhancement_artifact_path,
                answers_job_id=job_id,
                provider=internal_session.provider if internal_session else session.provider,
                api_key=internal_session.api_key if internal_session else "",
                preferred_model=internal_session.llm_model if internal_session else session.llm_model,
                style=payload.enhancement_style,
                session_context={
                    "session_id": session.session_id,
                    "provider": session.provider,
                    "llm_model": session.llm_model,
                    "case_name": session.case_name,
                    "user_information_needs": session.user_information_needs,
                },
                answers=[self._serialize_answer_for_enhancer(answer) for answer in answers],
                bridge_context={
                    "criteria": [
                        {
                            "criterion_id": criterion.criterion_id,
                            "label": criterion.label,
                            "question_id": criterion.question_id,
                            "intent": criterion.intent,
                            "target_concepts": criterion.target_concepts,
                        }
                        for criterion in bridge_job.criteria
                    ],
                    "signatures": [
                        {
                            "criterion_id": signature.criterion_id,
                            "topic_tags": signature.topic_tags,
                            "action_tags": signature.action_tags,
                            "aliases": signature.aliases,
                        }
                        for signature in bridge_job.signatures
                    ],
                },
                knowledge_base_context={
                    "manifest": knowledge_base.manifest.model_dump(mode="json"),
                    "criteria": [criterion.model_dump(mode="json") for criterion in knowledge_base.criteria],
                },
                competency_questions_context=[
                    question.model_dump(mode="json") for question in competency_job.questions
                ],
            )
            llm_enhancement_available = enhancement_result.available
            llm_enhancement_applied = enhancement_result.applied
            llm_provider = enhancement_result.provider
            llm_model = enhancement_result.model
            llm_notes = enhancement_result.notes
            if enhancement_result.applied:
                enriched_by_answer_id = {
                    item.answer_id: item for item in enhancement_result.answers
                }
                answers = [
                    answer.model_copy(
                        update={"enriched_answer": enriched_by_answer_id.get(answer.answer_id)}
                    )
                    for answer in answers
                ]

        generic_notes = [
            "As respostas são geradas a partir das perguntas de competência persistidas, das evidências da base de conhecimento e da sessão atual de necessidades informacionais.",
            "O fluxo é genérico como framework porque depende dos artefatos upstream, não de uma estrutura fixa exclusiva do caso BNDES.",
        ]
        bndes_specific_notes = [
            "Os resumos enfatizam preocupações contratuais recorrentes do BNDES, como auditoria, LGPD, penalidades e serviços críticos.",
        ]
        heuristic_notes = [
            "O status da resposta e o alinhamento com a necessidade do usuário são calculados heuristicamente a partir da contagem de evidências e da sobreposição de termos.",
            "Nenhuma interpretação jurídica final é realizada nesta fase.",
            "Quando habilitada, a LLM reescreve a resposta determinística em linguagem mais natural, mas não substitui o resultado apoiado em evidência.",
        ]

        artifact_payload = {
            "job_id": job_id,
            "knowledge_base_id": payload.knowledge_base_id,
            "competency_questions_job_id": payload.competency_questions_job_id,
            "session_id": payload.session_id,
            "onboarding_job_id": manifest.onboarding_job_id,
            "semantic_requirements_job_id": manifest.semantic_requirements_job_id,
            "semantic_bridge_job_id": manifest.semantic_bridge_job_id,
            "llm_enhancement_requested": llm_enhancement_requested,
            "llm_enhancement_available": llm_enhancement_available,
            "llm_enhancement_applied": llm_enhancement_applied,
            "llm_provider": llm_provider,
            "llm_model": llm_model,
            "enhancement_style": payload.enhancement_style,
            "enhancement_artifact_path": str(enhancement_artifact_path)
            if llm_enhancement_requested
            else None,
            "answers": [answer.model_dump(mode="json") for answer in answers],
            "ontology_bootstrap_job_id": payload.ontology_bootstrap_job_id,
            "ufo_projection_job_id": payload.ufo_projection_job_id,
            "semantic_ground_job_id": payload.semantic_ground_job_id,
            "generic_notes": generic_notes,
            "bndes_specific_notes": bndes_specific_notes,
            "heuristic_notes": heuristic_notes,
            "llm_notes": llm_notes,
        }
        write_json(answers_path, artifact_payload)

        response = GenerateAnswersJobResponse(
            job_id=job_id,
            status="completed",
            knowledge_base_id=payload.knowledge_base_id,
            competency_questions_job_id=payload.competency_questions_job_id,
            session_id=payload.session_id,
            onboarding_job_id=manifest.onboarding_job_id,
            semantic_requirements_job_id=manifest.semantic_requirements_job_id,
            semantic_bridge_job_id=manifest.semantic_bridge_job_id,
            ontology_bootstrap_job_id=payload.ontology_bootstrap_job_id,
            ufo_projection_job_id=payload.ufo_projection_job_id,
            semantic_ground_job_id=payload.semantic_ground_job_id,
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            answers_path=str(answers_path),
            enhancement_artifact_path=str(enhancement_artifact_path)
            if llm_enhancement_requested
            else None,
            answer_count=len(answers),
            llm_enhancement_requested=llm_enhancement_requested,
            llm_enhancement_available=llm_enhancement_available,
            llm_enhancement_applied=llm_enhancement_applied,
            enhancement_style=payload.enhancement_style,
            llm_provider=llm_provider,
            llm_model=llm_model,
            answers=answers,
            generic_notes=generic_notes,
            bndes_specific_notes=bndes_specific_notes,
            heuristic_notes=heuristic_notes,
            llm_notes=llm_notes,
        )
        get_artifact_store().save("", "generate_answers.response", response)
        return response

    def get_job(self, job_id: str) -> GenerateAnswersJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateAnswersJobResponse.model_validate(data)
        job_file = self.jobs_dir / job_id / "job.json"
        payload = read_json(job_file, default=None)
        if payload is None:
            return None
        return GenerateAnswersJobResponse.model_validate(payload)

    def get_comparative_question_set(self) -> PresetQuestionSetArtifact:
        return self.COMPARATIVE_QA_PRESET

    def ask_question(self, job_id: str, question: str) -> AskAnswersResponse:
        job = self.get_job(job_id)
        if job is None:
            raise ValueError(f"Answers job '{job_id}' was not found.")

        knowledge_base = self.knowledge_base_service.get_knowledge_base(job.knowledge_base_id)
        if knowledge_base is None:
            raise ValueError(f"Knowledge base '{job.knowledge_base_id}' was not found.")

        internal_session = self.user_information_needs_service.get_internal_session(job.session_id)
        ranked_answers = self._rank_answers(job.answers, question)[:3]
        supporting_answer_ids = [answer.answer_id for answer in ranked_answers]
        deterministic_answer = self._build_fallback_answer(ranked_answers)
        deterministic_evidence_explanation = self._build_fallback_evidence_explanation(
            ranked_answers
        )
        formal_artifacts_used = sorted(
            {artifact for answer in ranked_answers for artifact in answer.formal_artifacts_used}
        )
        formal_links_used = sorted(
            {link for answer in ranked_answers for link in answer.formal_grounding_links}
        )
        formal_answer_basis = self._build_formal_basis(ranked_answers)
        formal_evidence_explanation = self._build_formal_evidence_explanation(ranked_answers)
        suggested_next_questions = self._build_follow_up_questions(question, ranked_answers)

        if internal_session is not None and internal_session.has_api_key:
            try:
                prompt = {
                    "instruction": (
                        "Answer the user's question using the framework artifacts below. "
                        "Stay grounded in the provided answers and evidences. "
                        "Return JSON with keys enhanced_answer, evidence_explanation and suggested_next_questions."
                    ),
                    "question": question,
                    "deterministic_answer": deterministic_answer,
                    "deterministic_evidence_explanation": deterministic_evidence_explanation,
                    "supporting_answers": [answer.model_dump(mode="json") for answer in ranked_answers],
                    "knowledge_base_manifest": knowledge_base.manifest.model_dump(mode="json"),
                }
                raw_payload, model = self.answer_enhancer_service.generate_json(
                    provider=internal_session.provider,
                    api_key=internal_session.api_key,
                    preferred_model=internal_session.llm_model,
                    prompt=json.dumps(prompt, ensure_ascii=True),
                )
                parsed = self._safe_parse_json(raw_payload)
                return AskAnswersResponse(
                    question=question,
                    deterministic_answer=deterministic_answer,
                    displayed_answer=str(parsed.get("enhanced_answer", "")).strip()
                    or deterministic_answer,
                    llm_enhanced_answer=str(parsed.get("enhanced_answer", "")).strip() or None,
                    deterministic_evidence_explanation=deterministic_evidence_explanation,
                    formal_answer_basis=formal_answer_basis,
                    formal_artifacts_used=formal_artifacts_used,
                    formal_evidence_explanation=formal_evidence_explanation,
                    formal_links_used=formal_links_used,
                    llm_evidence_explanation=str(parsed.get("evidence_explanation", "")).strip()
                    or None,
                    suggested_next_questions=[
                        str(item) for item in parsed.get("suggested_next_questions", [])[:3]
                    ],
                    supporting_answer_ids=supporting_answer_ids,
                    llm_applied=True,
                    provider=internal_session.provider,
                    model=model,
                    notes=["The answer combined the LLM with the artifacts calculated earlier."],
                )
            except Exception as error:
                return AskAnswersResponse(
                    question=question,
                    deterministic_answer=deterministic_answer,
                    displayed_answer=deterministic_answer,
                    deterministic_evidence_explanation=deterministic_evidence_explanation,
                    formal_answer_basis=formal_answer_basis,
                    formal_artifacts_used=formal_artifacts_used,
                    formal_evidence_explanation=formal_evidence_explanation,
                    formal_links_used=formal_links_used,
                    suggested_next_questions=suggested_next_questions,
                    supporting_answer_ids=supporting_answer_ids,
                    llm_applied=False,
                    provider=internal_session.provider,
                    notes=[f"LLM fallback used after provider failure: {error}"],
                )

        return AskAnswersResponse(
            question=question,
            deterministic_answer=deterministic_answer,
            displayed_answer=deterministic_answer,
            deterministic_evidence_explanation=deterministic_evidence_explanation,
            formal_answer_basis=formal_answer_basis,
            formal_artifacts_used=formal_artifacts_used,
            formal_evidence_explanation=formal_evidence_explanation,
            formal_links_used=formal_links_used,
            suggested_next_questions=suggested_next_questions,
            supporting_answer_ids=supporting_answer_ids,
            llm_applied=False,
            notes=["The answer was assembled deterministically from the previously calculated answers and evidence."],
        )

    def compare_question(self, job_id: str, payload: CompareAnswersRequest) -> ComparativeAnswerResponse:
        question = payload.question.strip()
        if not question:
            raise ValueError("A non-empty question is required for comparison.")

        job = self.get_job(job_id)
        if job is None:
            raise ValueError(f"Answers job '{job_id}' was not found.")

        knowledge_base = self.knowledge_base_service.get_knowledge_base(job.knowledge_base_id)
        if knowledge_base is None:
            raise ValueError(f"Knowledge base '{job.knowledge_base_id}' was not found.")
        onboarding_job = self.execute_onboarding_service.get_job(job.onboarding_job_id)
        if onboarding_job is None:
            raise ValueError(f"Onboarding job '{job.onboarding_job_id}' was not found.")

        session = self.user_information_needs_service.get_internal_session(job.session_id)
        if session is None or not session.has_api_key:
            raise ValueError(
                "The final Q/A comparison requires an API key because the retrieval-only side depends on the LLM."
            )

        retrieval_evidences = self._retrieve_contract_clause_hits(
            onboarding_job_id=job.onboarding_job_id,
            contract_ids=[contract.contract_id for contract in onboarding_job.contracts],
            question=question,
        )
        retrieval_answer, retrieval_explanation, retrieval_model = self._generate_retrieval_only_answer(
            session=session,
            question=question,
            evidences=retrieval_evidences,
        )
        framework_response = self.ask_question(job_id=job_id, question=question)

        return ComparativeAnswerResponse(
            question=question,
            retrieval_only=RetrievalOnlyAnswerArtifact(
                answer=retrieval_answer,
                evidence_explanation=retrieval_explanation,
                evidence_ids=[str(item.get("evidence_id", "")) for item in retrieval_evidences if item.get("evidence_id")],
                evidence_count=len(retrieval_evidences),
                provider=session.provider,
                model=retrieval_model,
                notes=[
                    "This side sees only the retrieved contract excerpts and uses the LLM to answer from them.",
                    "It does not use ontology bootstrap, semantic grounding, or formal links.",
                ],
            ),
            framework=FrameworkAnswerArtifact(
                answer=framework_response.displayed_answer,
                deterministic_answer=framework_response.deterministic_answer,
                evidence_explanation=framework_response.llm_evidence_explanation
                or framework_response.deterministic_evidence_explanation,
                formal_answer_basis=framework_response.formal_answer_basis,
                formal_artifacts_used=framework_response.formal_artifacts_used,
                formal_links_used=framework_response.formal_links_used,
                supporting_answer_ids=framework_response.supporting_answer_ids,
                llm_applied=framework_response.llm_applied,
                provider=framework_response.provider,
                model=framework_response.model,
                notes=framework_response.notes,
            ),
            comparison_focus=[
                "What the retrieval-only side can quote directly from the contracts.",
                "What the full framework can construct from criteria, grounding, and formal artifacts.",
                "Whether the answer depends on interpreting concepts such as criticality rather than just retrieving clauses.",
            ],
            insight=self._build_comparison_insight(
                question=question,
                retrieval_only_answer=retrieval_answer,
                retrieval_evidence_count=len(retrieval_evidences),
                framework_response=framework_response,
            ),
        )

    def run_comparative_question_set(self, job_id: str) -> RunComparativeQuestionSetResponse:
        preset = self.get_comparative_question_set()
        comparisons = [
            self.compare_question(job_id=job_id, payload=CompareAnswersRequest(question=question))
            for question in preset.questions
        ]
        return RunComparativeQuestionSetResponse(
            set_id=preset.set_id,
            title=preset.title,
            description=preset.description,
            question_count=len(comparisons),
            comparisons=comparisons,
            notes=[
                "This comparison is intentionally limited to the final Q/A layer.",
                "Answer A uses retrieval plus LLM only. Answer B uses the whole semantic framework pipeline.",
                "The goal is to demonstrate the difference between information retrieval and knowledge construction.",
            ],
        )

    def _build_answers(
        self,
        questions,
        knowledge_base,
        onboarding_job_id: str,
        session_text: str,
        semantic_ground_job,
        formal_artifacts: list[str],
    ) -> list[GeneratedAnswerArtifact]:
        evidences_by_criterion: dict[str, list] = {}
        for evidence in knowledge_base.evidences:
            evidences_by_criterion.setdefault(evidence.criterion_id, []).append(evidence)
        links_by_criterion: dict[str, list] = {}
        if semantic_ground_job is not None:
            for link in semantic_ground_job.links:
                links_by_criterion.setdefault(link.criterion_id, []).append(link)

        answers: list[GeneratedAnswerArtifact] = []
        all_contract_ids = [contract.contract_id for contract in knowledge_base.contracts]
        for question in questions:
            evidences = evidences_by_criterion.get(question.criterion_id, [])[:3]
            ground_links = links_by_criterion.get(question.criterion_id, [])
            fallback_hits = []
            if not evidences:
                fallback_hits = self._retrieve_contract_clause_hits(
                    onboarding_job_id=onboarding_job_id,
                    contract_ids=question.contracts_covered or all_contract_ids,
                    question=question.question,
                )[:3]
            answer_status = self._resolve_answer_status(
                evidence_count=len(evidences) or len(fallback_hits),
                grounding_verdict=ground_links[0].grounding_verdict if ground_links else None,
            )
            user_need_alignment = self._resolve_alignment(
                session_text=session_text,
                question_text=question.question,
            )
            contracts = list(dict.fromkeys([evidence.contract_id for evidence in evidences])) or list(
                dict.fromkeys([evidence["contract_id"] for evidence in fallback_hits])
            )

            if evidences:
                answer_summary = (
                    f"{len(evidences)} evidência(s) foram encontradas em {len(contracts)} contrato(s) "
                    f"para responder à pergunta sobre {question.intent.lower()}."
                )
                rationale = (
                    f"A resposta usa a base de conhecimento gerada anteriormente e reutiliza cláusulas já vinculadas "
                    f"ao critério {question.criterion_id}."
                )
                if ground_links:
                    rationale = (
                        f"{rationale} O semantic ground classificou este critério como "
                        f"{ground_links[0].grounding_verdict.replace('_', ' ')}."
                    )
            elif fallback_hits:
                answer_summary = (
                    f"{len(fallback_hits)} trecho(s) de cláusula foram recuperados diretamente dos artefatos de onboarding em "
                    f"{len(contracts)} contrato(s), embora a KB ainda não tenha fundamentado este critério."
                )
                rationale = (
                    "A KB semântica não reteve evidência suficiente para este critério; por isso, a resposta usou como fallback as cláusulas contratuais mais fortes recuperadas diretamente do onboarding."
                )
                if ground_links:
                    rationale = (
                        f"{rationale} O veredito atual do semantic grounding é "
                        f"{ground_links[0].grounding_verdict.replace('_', ' ')}."
                    )
            else:
                answer_summary = (
                    "A base de conhecimento atual não contém evidência suficiente para responder com segurança."
                )
                rationale = (
                    "A pergunta foi preservada, mas a KB ainda não reuniu evidências vinculadas a este critério."
                )

            answers.append(
                GeneratedAnswerArtifact(
                    answer_id=f"answer_{question.question_id}",
                    question_id=question.question_id,
                    question=question.question,
                    criterion_id=question.criterion_id,
                    answer_status=answer_status,
                    user_need_alignment=user_need_alignment,
                    answer_summary=answer_summary,
                    rationale=rationale,
                    contracts_considered=contracts or question.contracts_covered,
                    artifacts_used=[
                        "user_information_needs",
                        "execute_onboarding",
                        "extract_semantic_requirements",
                        "generate_semantic_bridge",
                        "knowledge_base",
                        "generate_competency_questions",
                    ],
                    formal_artifacts_used=formal_artifacts,
                    formal_grounding_links=[link.link_id for link in ground_links],
                    formal_rationale=(
                        self._build_formal_rationale(ground_links)
                        if formal_artifacts
                        else None
                    ),
                    evidences=[
                        AnswerEvidenceArtifact(
                            evidence_id=evidence.evidence_id,
                            contract_id=evidence.contract_id,
                            clause_id=evidence.clause_id,
                            clause_title=evidence.clause_title,
                            source_path=evidence.source_path,
                            source_name=evidence.source_name,
                            evidence_excerpt=evidence.evidence_excerpt,
                        )
                        for evidence in evidences
                    ] + [
                        AnswerEvidenceArtifact(
                            evidence_id=evidence["evidence_id"],
                            contract_id=evidence["contract_id"],
                            clause_id=evidence["clause_id"],
                            clause_title=evidence["clause_title"],
                            source_path=evidence.get("source_path", ""),
                            source_name=evidence.get("source_name", ""),
                            evidence_excerpt=evidence["evidence_excerpt"],
                        )
                        for evidence in fallback_hits
                    ],
                )
            )
        return answers

    def _serialize_answer_for_enhancer(self, answer: GeneratedAnswerArtifact) -> dict:
        return {
            "answer_id": answer.answer_id,
            "question_id": answer.question_id,
            "question": answer.question,
            "criterion_id": answer.criterion_id,
            "answer_status": answer.answer_status,
            "user_need_alignment": answer.user_need_alignment,
            "answer_summary": answer.answer_summary,
            "rationale": answer.rationale,
            "contracts_considered": answer.contracts_considered,
            "artifacts_used": answer.artifacts_used,
            "evidences": [
                {
                    "evidence_id": evidence.evidence_id,
                    "contract_id": evidence.contract_id,
                    "clause_id": evidence.clause_id,
                    "clause_title": evidence.clause_title,
                    "source_name": evidence.source_name,
                    "evidence_excerpt": evidence.evidence_excerpt[:320],
                }
                for evidence in answer.evidences
            ],
        }

    def _resolve_answer_status(self, evidence_count: int, grounding_verdict: str | None = None) -> str:
        if grounding_verdict == "grounded":
            return "supported"
        if grounding_verdict == "partially_grounded":
            return "partial"
        if grounding_verdict == "contradictory":
            return "insufficient"
        if grounding_verdict in {"underspecified", "ungrounded"} and evidence_count >= 1:
            return "partial"
        if grounding_verdict in {"underspecified", "ungrounded"}:
            return "insufficient"
        if evidence_count >= 2:
            return "supported"
        if evidence_count == 1:
            return "partial"
        return "insufficient"

    def _resolve_alignment(self, session_text: str, question_text: str) -> str:
        session_tokens = set(self._tokenize(session_text))
        question_tokens = set(self._tokenize(question_text))
        overlap = len(session_tokens.intersection(question_tokens))
        if overlap >= 3:
            return "direct"
        if overlap >= 1:
            return "related"
        return "background"

    def _tokenize(self, value: str) -> list[str]:
        normalized_value = unicodedata.normalize("NFKD", value)
        ascii_like = "".join(character for character in normalized_value if not unicodedata.combining(character))
        normalized = "".join(character.lower() if character.isalnum() else " " for character in ascii_like)
        return [token for token in normalized.split() if len(token) >= 4]

    def _rank_answers(
        self, answers: list[GeneratedAnswerArtifact], question: str
    ) -> list[GeneratedAnswerArtifact]:
        question_tokens = set(self._tokenize(question))
        scored = []
        for answer in answers:
            haystack_tokens = set(
                self._tokenize(
                    " ".join(
                        [
                            answer.question,
                            answer.answer_summary,
                            answer.rationale,
                            " ".join(evidence.evidence_excerpt for evidence in answer.evidences),
                        ]
                    )
                )
            )
            scored.append((len(question_tokens.intersection(haystack_tokens)), answer))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored if item[0] > 0] or answers[:3]

    def _build_fallback_answer(self, answers: list[GeneratedAnswerArtifact]) -> str:
        if not answers:
            return "I could not find enough previously calculated answers to respond safely."
        return " ".join(answer.answer_summary for answer in answers[:2])

    def _build_fallback_evidence_explanation(self, answers: list[GeneratedAnswerArtifact]) -> str:
        evidences = [evidence for answer in answers for evidence in answer.evidences][:3]
        if not evidences:
            return "This question did not find strong evidence in the current knowledge base."
        return " ; ".join(
            f"{evidence.contract_id}: {evidence.clause_title}" for evidence in evidences
        )

    def _build_follow_up_questions(
        self, question: str, answers: list[GeneratedAnswerArtifact]
    ) -> list[str]:
        if not answers:
            return [f"Are there additional contracts that could help answer this better: {question}?"]
        return [f"What else does criterion {answer.criterion_id} show about this topic?" for answer in answers[:2]]

    def _build_formal_basis(self, answers: list[GeneratedAnswerArtifact]) -> str | None:
        artifacts = sorted({artifact for answer in answers for artifact in answer.formal_artifacts_used})
        if not artifacts:
            return None
        return "The formal answer relies on " + ", ".join(artifacts) + "."

    def _build_formal_evidence_explanation(
        self, answers: list[GeneratedAnswerArtifact]
    ) -> str | None:
        links = sorted({link for answer in answers for link in answer.formal_grounding_links})
        if not links:
            return None
        return "Formal links used: " + ", ".join(links[:5])

    def _build_formal_rationale(self, ground_links) -> str:
        if not ground_links:
            return "A resposta usa a trilha formal explícita gerada na fase de semantic ground."
        link = ground_links[0]
        return (
            "A resposta também usa a trilha formal explícita gerada na fase de semantic ground. "
            f"O principal veredito de grounding foi {link.grounding_verdict.replace('_', ' ')} com "
            f"{len(link.satisfied_condition_ids)} condição(ões) satisfeita(s) e "
            f"{len(link.missing_condition_ids)} condição(ões) faltante(s)."
        )

    def _retrieve_contract_clause_hits(
        self,
        *,
        onboarding_job_id: str,
        contract_ids: list[str],
        question: str,
    ) -> list[dict[str, str]]:
        question_tokens = set(self._tokenize(question))
        scored = []
        for contract_id in contract_ids:
            contract = self.execute_onboarding_service.get_contract(onboarding_job_id, contract_id)
            if contract is None:
                continue
            for clause in contract.clauses:
                haystack = " ".join([contract.contract_id, clause.title, clause.text, clause.evidence_excerpt])
                score = len(question_tokens.intersection(set(self._tokenize(haystack))))
                if score <= 0:
                    continue
                scored.append(
                    (
                        score,
                        {
                            "evidence_id": f"{contract.contract_id}:{clause.clause_id}",
                            "contract_id": contract.contract_id,
                            "clause_id": clause.clause_id,
                            "clause_title": clause.title,
                            "source_path": contract.source_path,
                            "source_name": contract.source_name,
                            "evidence_excerpt": clause.evidence_excerpt or clause.text[:320],
                        },
                    )
                )
        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored[:6]]

    def _generate_retrieval_only_answer(
        self, *, session, question: str, evidences: list[dict[str, str]]
    ) -> tuple[str, str, str | None]:
        if not evidences:
            return (
                "The retrieval-only baseline could not find enough directly matching excerpts to answer safely.",
                "No directly matching contract excerpts were retrieved.",
                None,
            )
        prompt = json.dumps(
            {
                "instruction": (
                    "You are the retrieval-only baseline. Answer the question using only the retrieved "
                    "contract excerpts below. Do not use ontology, semantic grounding, or external "
                    "assumptions. If the retrieved evidence is insufficient, say so explicitly. "
                    "Return strict JSON with keys answer and evidence_explanation."
                ),
                "question": question,
                "retrieved_contract_excerpts": [
                    {
                        "contract_id": evidence["contract_id"],
                        "clause_id": evidence["clause_id"],
                        "clause_title": evidence["clause_title"],
                        "excerpt": evidence["evidence_excerpt"],
                    }
                    for evidence in evidences
                ],
            },
            ensure_ascii=False,
        )
        try:
            raw_payload, model = self.answer_enhancer_service.generate_json(
                provider=session.provider,
                api_key=session.api_key,
                preferred_model=session.llm_model,
                prompt=prompt,
            )
            parsed = self._safe_parse_json(raw_payload)
            answer = str(parsed.get("answer", "")).strip()
            explanation = str(parsed.get("evidence_explanation", "")).strip()
            if not answer:
                answer = "The retrieval-only baseline did not produce a usable answer."
            if not explanation:
                explanation = self._build_retrieval_evidence_explanation(evidences)
            return answer, explanation, model
        except Exception:
            fallback_answer = (
                "The retrieval-only baseline could not produce a stable LLM answer for this question. "
                "Below are the closest excerpts retrieved directly from the contracts."
            )
            fallback_explanation = self._build_retrieval_evidence_explanation(evidences)
            return fallback_answer, fallback_explanation, getattr(session, "llm_model", None)

    def _build_retrieval_evidence_explanation(self, evidences: list[dict[str, str]]) -> str:
        if not evidences:
            return "No directly matching contract excerpts were retrieved."
        return "Retrieved excerpts: " + " ; ".join(
            f"{evidence['contract_id']} / {evidence['clause_title']}" for evidence in evidences[:4]
        )

    def _build_comparison_insight(
        self,
        *,
        question: str,
        retrieval_only_answer: str,
        retrieval_evidence_count: int,
        framework_response: AskAnswersResponse,
    ) -> str:
        if framework_response.formal_artifacts_used:
            return (
                "This question is better served by the full framework because answering it depends on "
                "constructed semantics, formal grounding, and cross-artifact interpretation rather than "
                f"only {retrieval_evidence_count} retrieved excerpts."
            )
        if retrieval_evidence_count <= 1:
            return (
                "The retrieval-only side found very little directly matching text, so the framework answer "
                "is more useful because it reuses prior semantic structuring instead of quoting sparse evidence."
            )
        if len(retrieval_only_answer) < 80:
            return (
                "The retrieval-only side remained shallow, while the framework answer could synthesize the "
                "question from previously grounded criteria."
            )
        return (
            "The comparison shows the difference between retrieving passages and answering from the full "
            "knowledge-construction pipeline."
        )

    def _safe_parse_json(self, raw_payload: str) -> dict:
        normalized = raw_payload.strip()
        if normalized.startswith("```"):
            normalized = normalized.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        return json.loads(normalized)
