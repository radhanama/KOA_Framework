import {
  AskAnswersRequest,
  AskAnswersResponse,
  BaseOntologyDocument,
  ClarificationCommitmentCreateRequest,
  ClarificationCycleJobResponse,
  ComparativeAnswerResponse,
  CompareAnswersRequest,
  ContractModelArtifact,
  FormalOntologyListResponse,
  GenerateDataSourceAnalysisJobResponse,
  GenerateDataSourceAnalysisRequest,
  GenerateAnswersJobResponse,
  GenerateAnswersRequest,
  GenerateCompetencyQuestionsJobResponse,
  GenerateCompetencyQuestionsRequest,
  GenerateDecisionConsistencyJobResponse,
  GenerateDecisionConsistencyRequest,
  GenerateDecisionExplanationsJobResponse,
  GenerateDecisionExplanationsRequest,
  GenerateDecisionListJobResponse,
  GenerateDecisionListRequest,
  GenerateDecisionLogicJobResponse,
  GenerateDecisionLogicRequest,
  GenerateKnowledgeBaseJobResponse,
  GenerateKnowledgeBaseRequest,
  GenerateOntologyBootstrapJobResponse,
  GenerateOntologyBootstrapRequest,
  GenerateSemanticGroundJobResponse,
  GenerateSemanticGroundRequest,
  GenerateUfoProjectionJobResponse,
  GenerateUfoProjectionRequest,
  KnowledgeBaseDocument,
  OnboardingContractDetailResponse,
  OnboardingJobResponse,
  PresetQuestionSetArtifact,
  ProviderOption,
  RegisterSourceRequest,
  RegisterSourceResponse,
  RunComparativeQuestionSetResponse,
  SelectSourceRequest,
  SelectSourceResponse,
  SemanticBridgeJobResponse,
  SemanticBridgeRequest,
  SemanticRequirementsJobResponse,
  SemanticRequirementsRequest,
  SessionCreateRequest,
  SessionCreateResponse,
  SessionReadResponse,
  SourceFileItem,
  SourceRecord,
  GenerateUserIntentJobResponse,
  GenerateUserIntentRequest,
} from "./schemas";

const V2_API_BASE_URL =
  (import.meta.env.VITE_V2_API_BASE_URL as string | undefined) ??
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ??
  "http://localhost:8001";

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `HTTP ${response.status}`);
  }
  return (await response.json()) as T;
}

async function requestJson<T>(
  baseUrl: string,
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`, init);
  return handleResponse<T>(response);
}

function postJson<T>(baseUrl: string, path: string, payload: unknown): Promise<T> {
  return requestJson<T>(baseUrl, path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
}

export function getConfiguredApiTargets(): { v2: string } {
  return {
    v2: V2_API_BASE_URL,
  };
}

export async function fetchProviders(): Promise<ProviderOption[]> {
  return requestJson<ProviderOption[]>(
    V2_API_BASE_URL,
    "/api/user_information_needs/providers",
  );
}

export async function createSession(
  payload: SessionCreateRequest,
): Promise<SessionCreateResponse> {
  return postJson<SessionCreateResponse>(
    V2_API_BASE_URL,
    "/api/user_information_needs/session",
    payload,
  );
}

export async function readSession(sessionId: string): Promise<SessionReadResponse> {
  return requestJson<SessionReadResponse>(
    V2_API_BASE_URL,
    `/api/user_information_needs/session/${sessionId}`,
  );
}

export async function saveClarificationCommitment(
  payload: ClarificationCommitmentCreateRequest,
): Promise<SessionReadResponse> {
  return postJson<SessionReadResponse>(
    V2_API_BASE_URL,
    "/api/user_information_needs/session/clarifications",
    payload,
  );
}

export async function listSources(): Promise<SourceRecord[]> {
  return requestJson<SourceRecord[]>(
    V2_API_BASE_URL,
    "/api/multiple_data_sources/sources",
  );
}

export async function registerSource(
  payload: RegisterSourceRequest,
): Promise<RegisterSourceResponse> {
  return postJson<RegisterSourceResponse>(
    V2_API_BASE_URL,
    "/api/multiple_data_sources/sources/register",
    payload,
  );
}

export async function uploadSourceFiles(
  files: File[],
  name?: string,
): Promise<RegisterSourceResponse> {
  const formData = new FormData();
  files.forEach((file) => formData.append("files", file));
  if (name) {
    formData.append("name", name);
  }

  return requestJson<RegisterSourceResponse>(
    V2_API_BASE_URL,
    "/api/multiple_data_sources/sources/upload",
    {
      method: "POST",
      body: formData,
    },
  );
}

export async function listSourceFiles(sourceId: string): Promise<SourceFileItem[]> {
  return requestJson<SourceFileItem[]>(
    V2_API_BASE_URL,
    `/api/multiple_data_sources/sources/${sourceId}/files`,
  );
}

export async function selectSource(
  payload: SelectSourceRequest,
): Promise<SelectSourceResponse> {
  return postJson<SelectSourceResponse>(
    V2_API_BASE_URL,
    "/api/multiple_data_sources/sources/select",
    payload,
  );
}

export async function startOnboarding(payload: {
  source_id: string;
  file_paths: string[];
  session_id?: string;
  use_llm_disambiguation?: boolean;
  ontology_bootstrap_job_id?: string | null;
  governed_mode?: boolean;
  disambiguation_mode?: "auto" | "assistive" | "strict";
}): Promise<OnboardingJobResponse> {
  return postJson<OnboardingJobResponse>(
    V2_API_BASE_URL,
    "/api/execute_onboarding/jobs",
    payload,
  );
}

export async function runV2OnboardingPipeline(payload: {
  source_id: string;
  file_paths: string[];
  session_id?: string;
  use_llm_disambiguation?: boolean;
  disambiguation_mode?: "auto" | "assistive" | "strict";
}): Promise<OnboardingJobResponse> {
  return postJson<OnboardingJobResponse>(
    V2_API_BASE_URL,
    "/api/v2/pipelines/onboarding",
    payload,
  );
}

export async function runV2GovernedOnboardingPipeline(payload: {
  source_id: string;
  file_paths: string[];
  session_id?: string;
  base_ontology_id: string;
  selection_strategy?: "coverage_and_diversity" | "largest_contracts";
  max_gold_contracts?: number;
  use_llm_disambiguation?: boolean;
  disambiguation_mode?: "auto" | "assistive" | "strict";
}): Promise<OnboardingJobResponse> {
  return postJson<OnboardingJobResponse>(
    V2_API_BASE_URL,
    "/api/v2/pipelines/governed-onboarding",
    payload,
  );
}

export async function listBaseOntologies(): Promise<FormalOntologyListResponse> {
  return requestJson<FormalOntologyListResponse>(
    V2_API_BASE_URL,
    "/api/formal_ontology/base",
  );
}

export async function getBaseOntology(ontologyId: string): Promise<BaseOntologyDocument> {
  return requestJson<BaseOntologyDocument>(
    V2_API_BASE_URL,
    `/api/formal_ontology/base/${ontologyId}`,
  );
}

export async function startOntologyBootstrapGeneration(
  payload: GenerateOntologyBootstrapRequest,
): Promise<GenerateOntologyBootstrapJobResponse> {
  return postJson<GenerateOntologyBootstrapJobResponse>(
    V2_API_BASE_URL,
    "/api/generate_ontology_bootstrap/jobs",
    payload,
  );
}

export async function getOntologyBootstrapJob(
  jobId: string,
): Promise<GenerateOntologyBootstrapJobResponse> {
  return requestJson<GenerateOntologyBootstrapJobResponse>(
    V2_API_BASE_URL,
    `/api/generate_ontology_bootstrap/jobs/${jobId}`,
  );
}

export async function startUfoProjectionGeneration(
  payload: GenerateUfoProjectionRequest,
): Promise<GenerateUfoProjectionJobResponse> {
  return postJson<GenerateUfoProjectionJobResponse>(
    V2_API_BASE_URL,
    "/api/generate_ufo_projection/jobs",
    payload,
  );
}

export async function runV2FormalPipeline(payload: {
  onboarding_job_id: string;
  ontology_bootstrap_job_id: string;
  base_ontology_id: string;
}): Promise<GenerateUfoProjectionJobResponse> {
  return postJson<GenerateUfoProjectionJobResponse>(
    V2_API_BASE_URL,
    "/api/v2/pipelines/formal",
    payload,
  );
}

export async function getUfoProjectionJob(
  jobId: string,
): Promise<GenerateUfoProjectionJobResponse> {
  return requestJson<GenerateUfoProjectionJobResponse>(
    V2_API_BASE_URL,
    `/api/generate_ufo_projection/jobs/${jobId}`,
  );
}

export async function startSemanticGroundGeneration(
  payload: GenerateSemanticGroundRequest,
): Promise<GenerateSemanticGroundJobResponse> {
  return postJson<GenerateSemanticGroundJobResponse>(
    V2_API_BASE_URL,
    "/api/generate_semantic_ground/jobs",
    payload,
  );
}

export async function getSemanticGroundJob(
  jobId: string,
): Promise<GenerateSemanticGroundJobResponse> {
  return requestJson<GenerateSemanticGroundJobResponse>(
    V2_API_BASE_URL,
    `/api/generate_semantic_ground/jobs/${jobId}`,
  );
}

export async function startClarificationCycle(payload: {
  session_id: string;
  semantic_requirements_job_id: string;
  semantic_ground_job_id: string;
}): Promise<ClarificationCycleJobResponse> {
  return postJson<ClarificationCycleJobResponse>(
    V2_API_BASE_URL,
    "/api/epistemic_clarification_cycle/jobs",
    payload,
  );
}

export async function getOnboardingJob(jobId: string): Promise<OnboardingJobResponse> {
  return requestJson<OnboardingJobResponse>(
    V2_API_BASE_URL,
    `/api/execute_onboarding/jobs/${jobId}`,
  );
}

export async function getOnboardingContract(
  jobId: string,
  contractId: string,
): Promise<ContractModelArtifact> {
  return requestJson<ContractModelArtifact>(
    V2_API_BASE_URL,
    `/api/execute_onboarding/jobs/${jobId}/contracts/${contractId}`,
  );
}

export async function getOnboardingContractDetail(
  jobId: string,
  contractId: string,
): Promise<OnboardingContractDetailResponse> {
  return requestJson<OnboardingContractDetailResponse>(
    V2_API_BASE_URL,
    `/api/execute_onboarding/jobs/${jobId}/contracts/${contractId}/detail`,
  );
}

export async function startSemanticRequirementsExtraction(
  payload: SemanticRequirementsRequest,
): Promise<SemanticRequirementsJobResponse> {
  return postJson<SemanticRequirementsJobResponse>(
    V2_API_BASE_URL,
    "/api/extract_semantic_requirements/jobs",
    payload,
  );
}

export async function startUserIntentExtraction(
  payload: GenerateUserIntentRequest,
): Promise<GenerateUserIntentJobResponse> {
  return postJson<GenerateUserIntentJobResponse>(
    V2_API_BASE_URL,
    "/api/extract_user_intent/jobs",
    payload,
  );
}

export async function startDecisionLogicGeneration(
  payload: GenerateDecisionLogicRequest,
): Promise<GenerateDecisionLogicJobResponse> {
  return postJson<GenerateDecisionLogicJobResponse>(
    V2_API_BASE_URL,
    "/api/generate_decision_logic/jobs",
    payload,
  );
}

export async function startDataSourceAnalysis(
  payload: GenerateDataSourceAnalysisRequest,
): Promise<GenerateDataSourceAnalysisJobResponse> {
  return postJson<GenerateDataSourceAnalysisJobResponse>(
    V2_API_BASE_URL,
    "/api/analyze_data_sources/jobs",
    payload,
  );
}

export async function getSemanticRequirementsJob(
  jobId: string,
): Promise<SemanticRequirementsJobResponse> {
  return requestJson<SemanticRequirementsJobResponse>(
    V2_API_BASE_URL,
    `/api/extract_semantic_requirements/jobs/${jobId}`,
  );
}

export async function startSemanticBridge(
  payload: SemanticBridgeRequest,
): Promise<SemanticBridgeJobResponse> {
  return postJson<SemanticBridgeJobResponse>(
    V2_API_BASE_URL,
    "/api/generate_semantic_bridge/jobs",
    payload,
  );
}

export async function getSemanticBridgeJob(
  jobId: string,
): Promise<SemanticBridgeJobResponse> {
  return requestJson<SemanticBridgeJobResponse>(
    V2_API_BASE_URL,
    `/api/generate_semantic_bridge/jobs/${jobId}`,
  );
}

export async function startKnowledgeBaseGeneration(
  payload: GenerateKnowledgeBaseRequest,
): Promise<GenerateKnowledgeBaseJobResponse> {
  return postJson<GenerateKnowledgeBaseJobResponse>(
    V2_API_BASE_URL,
    "/api/generate_knowledge_base/jobs",
    payload,
  );
}

export async function runV2SemanticPipeline(payload: {
  session_id: string;
  onboarding_job_id: string;
}): Promise<GenerateKnowledgeBaseJobResponse> {
  return postJson<GenerateKnowledgeBaseJobResponse>(
    V2_API_BASE_URL,
    "/api/v2/pipelines/semantic",
    payload,
  );
}

export async function getKnowledgeBaseGenerationJob(
  jobId: string,
): Promise<GenerateKnowledgeBaseJobResponse> {
  return requestJson<GenerateKnowledgeBaseJobResponse>(
    V2_API_BASE_URL,
    `/api/generate_knowledge_base/jobs/${jobId}`,
  );
}

export async function getKnowledgeBase(
  knowledgeBaseId: string,
): Promise<KnowledgeBaseDocument> {
  return requestJson<KnowledgeBaseDocument>(
    V2_API_BASE_URL,
    `/api/knowledge_base/${knowledgeBaseId}`,
  );
}

export async function startCompetencyQuestionsGeneration(
  payload: GenerateCompetencyQuestionsRequest,
): Promise<GenerateCompetencyQuestionsJobResponse> {
  return postJson<GenerateCompetencyQuestionsJobResponse>(
    V2_API_BASE_URL,
    "/api/generate_competency_questions/jobs",
    payload,
  );
}

export async function getCompetencyQuestionsJob(
  jobId: string,
): Promise<GenerateCompetencyQuestionsJobResponse> {
  return requestJson<GenerateCompetencyQuestionsJobResponse>(
    V2_API_BASE_URL,
    `/api/generate_competency_questions/jobs/${jobId}`,
  );
}

export async function startAnswersGeneration(
  payload: GenerateAnswersRequest,
): Promise<GenerateAnswersJobResponse> {
  return postJson<GenerateAnswersJobResponse>(
    V2_API_BASE_URL,
    "/api/generate_answers/jobs",
    payload,
  );
}

export async function startDecisionListGeneration(
  payload: GenerateDecisionListRequest,
): Promise<GenerateDecisionListJobResponse> {
  return postJson<GenerateDecisionListJobResponse>(
    V2_API_BASE_URL,
    "/api/generate_decision_list/jobs",
    payload,
  );
}

export async function startDecisionExplanationsGeneration(
  payload: GenerateDecisionExplanationsRequest,
): Promise<GenerateDecisionExplanationsJobResponse> {
  return postJson<GenerateDecisionExplanationsJobResponse>(
    V2_API_BASE_URL,
    "/api/generate_decision_explanations/jobs",
    payload,
  );
}

export async function startDecisionConsistencyGeneration(
  payload: GenerateDecisionConsistencyRequest,
): Promise<GenerateDecisionConsistencyJobResponse> {
  return postJson<GenerateDecisionConsistencyJobResponse>(
    V2_API_BASE_URL,
    "/api/generate_decision_consistency/jobs",
    payload,
  );
}

export async function runV2AnswerPipeline(payload: {
  session_id: string;
  knowledge_base_id: string;
  ontology_bootstrap_job_id: string;
  ufo_projection_job_id: string;
  semantic_requirements_job_id?: string;
  semantic_bridge_job_id?: string;
  use_llm_enhancer?: boolean;
  enhancement_style?: "short" | "detailed" | "executive" | "technical";
}): Promise<GenerateAnswersJobResponse> {
  return postJson<GenerateAnswersJobResponse>(
    V2_API_BASE_URL,
    "/api/v2/pipelines/answers",
    payload,
  );
}

export async function getAnswersJob(
  jobId: string,
): Promise<GenerateAnswersJobResponse> {
  return requestJson<GenerateAnswersJobResponse>(
    V2_API_BASE_URL,
    `/api/generate_answers/jobs/${jobId}`,
  );
}

export async function askAnswersQuestion(
  jobId: string,
  payload: AskAnswersRequest,
): Promise<AskAnswersResponse> {
  return postJson<AskAnswersResponse>(
    V2_API_BASE_URL,
    `/api/generate_answers/jobs/${jobId}/ask`,
    payload,
  );
}

export async function compareAnswersQuestion(
  jobId: string,
  payload: CompareAnswersRequest,
): Promise<ComparativeAnswerResponse> {
  return postJson<ComparativeAnswerResponse>(
    V2_API_BASE_URL,
    `/api/generate_answers/jobs/${jobId}/compare`,
    payload,
  );
}

export async function getComparativeQuestionSet(): Promise<PresetQuestionSetArtifact> {
  return requestJson<PresetQuestionSetArtifact>(
    V2_API_BASE_URL,
    "/api/generate_answers/comparative-question-set",
  );
}

export async function runComparativeQuestionSet(
  jobId: string,
): Promise<RunComparativeQuestionSetResponse> {
  return requestJson<RunComparativeQuestionSetResponse>(
    V2_API_BASE_URL,
    `/api/generate_answers/jobs/${jobId}/compare/preset`,
    {
      method: "POST",
    },
  );
}

// ── KOA full pipeline ────────────────────────────────────────────────────

export type KoaRunStatus = "pending" | "running" | "paused" | "completed" | "error";
export type KoaStageStatus = "pending" | "running" | "completed" | "skipped" | "error";
export type JobRole = "primary" | "formal" | "interactive";

export interface JobMetadata {
  slug: string;
  label: string;
  summary: string;
  role: JobRole;
  view_kind: string;
  pauses_pipeline: boolean;
  automated: boolean;
}

export interface PipelineScheduleResponse {
  pipeline_name: string;
  jobs: JobMetadata[];
}

export interface KoaStageState {
  name: string;
  status: KoaStageStatus;
  job_id: string | null;
  artifact_directory: string | null;
  summary: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface KoaRunStateResponse {
  run_id: string;
  status: KoaRunStatus;
  pipeline_name: string;
  pipeline_schedule: JobMetadata[];
  current_stage: string | null;
  paused_reason: string | null;
  error_message: string | null;
  started_at: string;
  updated_at: string;
  completed_at: string | null;
  stages: KoaStageState[];
  refs: Record<string, string | null>;
  open_clarification_count: number;
}

export async function getPipelineSchedule(pipelineName: string): Promise<PipelineScheduleResponse> {
  return requestJson<PipelineScheduleResponse>(
    V2_API_BASE_URL,
    `/api/koa/pipelines/${pipelineName}/schedule`,
  );
}

export async function getKoaRunSchedule(runId: string): Promise<PipelineScheduleResponse> {
  return requestJson<PipelineScheduleResponse>(V2_API_BASE_URL, `/api/koa/runs/${runId}/schedule`);
}

export interface KoaRunRequest {
  session_id: string;
  source_id: string;
  file_paths?: string[];
  base_ontology_id?: string;
  use_llm_disambiguation?: boolean;
  disambiguation_mode?: string;
  selection_strategy?: string;
  max_gold_contracts?: number;
  use_llm_enhancer?: boolean;
  enhancement_style?: string;
}

export async function startKoaRun(payload: KoaRunRequest): Promise<KoaRunStateResponse> {
  return postJson<KoaRunStateResponse>(V2_API_BASE_URL, "/api/koa/runs", payload);
}

export async function getKoaRun(runId: string): Promise<KoaRunStateResponse> {
  return requestJson<KoaRunStateResponse>(V2_API_BASE_URL, `/api/koa/runs/${runId}`);
}

export async function resumeKoaRun(runId: string): Promise<KoaRunStateResponse> {
  return requestJson<KoaRunStateResponse>(V2_API_BASE_URL, `/api/koa/runs/${runId}/resume`, {
    method: "POST",
  });
}

export async function getUserIntentJob(jobId: string): Promise<GenerateUserIntentJobResponse> {
  return requestJson<GenerateUserIntentJobResponse>(V2_API_BASE_URL, `/api/extract_user_intent/jobs/${jobId}`);
}

export async function getDecisionLogicJob(jobId: string): Promise<GenerateDecisionLogicJobResponse> {
  return requestJson<GenerateDecisionLogicJobResponse>(V2_API_BASE_URL, `/api/generate_decision_logic/jobs/${jobId}`);
}

export async function getDataSourceAnalysisJob(jobId: string): Promise<GenerateDataSourceAnalysisJobResponse> {
  return requestJson<GenerateDataSourceAnalysisJobResponse>(V2_API_BASE_URL, `/api/analyze_data_sources/jobs/${jobId}`);
}

export async function getDecisionListJob(jobId: string): Promise<GenerateDecisionListJobResponse> {
  return requestJson<GenerateDecisionListJobResponse>(V2_API_BASE_URL, `/api/generate_decision_list/jobs/${jobId}`);
}

export async function getDecisionExplanationsJob(jobId: string): Promise<GenerateDecisionExplanationsJobResponse> {
  return requestJson<GenerateDecisionExplanationsJobResponse>(V2_API_BASE_URL, `/api/generate_decision_explanations/jobs/${jobId}`);
}

export async function getDecisionConsistencyJob(jobId: string): Promise<GenerateDecisionConsistencyJobResponse> {
  return requestJson<GenerateDecisionConsistencyJobResponse>(V2_API_BASE_URL, `/api/generate_decision_consistency/jobs/${jobId}`);
}

export async function getClarificationCycleJob(jobId: string): Promise<ClarificationCycleJobResponse> {
  return requestJson<ClarificationCycleJobResponse>(V2_API_BASE_URL, `/api/epistemic_clarification_cycle/jobs/${jobId}`);
}
