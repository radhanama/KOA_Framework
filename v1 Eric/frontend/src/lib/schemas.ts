export type ProviderId = "gemini" | "openai" | "anthropic";

export interface ProviderOption {
  id: ProviderId;
  label: string;
}

export interface SessionCreateRequest {
  provider: ProviderId;
  api_key: string;
  llm_model?: string;
  user_information_needs: string;
  case_name?: string;
}

export interface SessionCreateResponse {
  session_id: string;
  provider: ProviderId;
  llm_model?: string | null;
  case_name?: string | null;
  user_information_needs_preview: string;
  has_api_key: boolean;
  created_at: string;
  clarification_commitments: ClarificationCommitment[];
}

export interface SessionReadResponse {
  session_id: string;
  provider: ProviderId;
  llm_model?: string | null;
  user_information_needs: string;
  case_name?: string | null;
  has_api_key: boolean;
  created_at: string;
  clarification_commitments: ClarificationCommitment[];
}

export interface ClarificationCommitment {
  commitment_id: string;
  category: string;
  question: string;
  selected_option: string;
  rationale?: string | null;
  source_stage: string;
  policy_key?: string | null;
  formal_rule?: string | null;
  affected_stages: string[];
  expected_after_state?: string | null;
  created_at: string;
}

export interface ClarificationCommitmentCreateRequest {
  session_id: string;
  category: string;
  question: string;
  selected_option: string;
  rationale?: string | null;
  source_stage: string;
  policy_key?: string | null;
  formal_rule?: string | null;
  affected_stages?: string[];
  expected_after_state?: string | null;
}

export type EnhancementStyle = "short" | "detailed" | "executive" | "technical";

export type SourceKind = "directory";
export type SupportedFileType = "txt" | "pdf";

export interface SourceRecord {
  source_id: string;
  name: string;
  path: string;
  source_kind: SourceKind;
  supported_extensions: SupportedFileType[];
  is_selected: boolean;
  selected_file_paths: string[];
  exists: boolean;
  created_at: string;
}

export interface SourceFileItem {
  file_id: string;
  name: string;
  path: string;
  extension: SupportedFileType;
  size_bytes: number;
}

export interface RegisterSourceRequest {
  name: string;
  path: string;
  source_kind: SourceKind;
}

export interface RegisterSourceResponse {
  source: SourceRecord;
}

export interface SelectSourceRequest {
  source_id: string;
  selected_file_paths: string[];
}

export interface SelectSourceResponse {
  source: SourceRecord;
}

export interface OnboardedContractArtifact {
  contract_id: string;
  source_path: string;
  file_type: string;
  text_length: number;
  clause_count: number;
  contract_model_path: string;
  contract_prolog_path?: string | null;
  source_links_path: string;
  trust_report_path: string;
}

export interface ClauseArtifact {
  clause_id: string;
  title: string;
  text: string;
  evidence_excerpt: string;
}

export interface ContractModelArtifact {
  contract_id: string;
  source_path: string;
  source_name: string;
  file_type: string;
  text_length: number;
  metadata: Record<string, string | number>;
  clauses: ClauseArtifact[];
  raw_text_preview: string;
}

export interface OnboardingRequest {
  source_id: string;
  file_paths: string[];
}

export interface OnboardingAlignmentIssue {
  contract_id: string;
  issue_type: string;
  field: string;
  severity: string;
  clause_id?: string | null;
  title?: string | null;
  message?: string | null;
  why_it_happened?: string | null;
  action_taken?: string | null;
  bootstrap_status?: string | null;
}

export interface OnboardingAmbiguityIssue {
  contract_id: string;
  issue_type: string;
  question: string;
  resolution_mode: "auto" | "assistive" | "strict";
  context_excerpt?: string | null;
}

export interface OnboardingDisambiguationEvent {
  contract_id: string;
  resolved_by: string;
  question: string;
  selected_option?: string | null;
  rejected_option?: string | null;
  comparison_summary?: string | null;
  rationale: string;
  decision_factors: string[];
  likely_sections: string[];
}

export interface ClauseSourceLink {
  clause_id: string;
  source_path: string;
  source_name: string;
  evidence_excerpt: string;
}

export interface SourceLinksArtifact {
  contract_id: string;
  links: ClauseSourceLink[];
}

export interface TrustSupportArtifact {
  contract_id: string;
  source_path: string;
  generated_steps: string[];
  warnings: string[];
  provenance_summary: string;
}

export interface OnboardingContractDetailResponse {
  contract: ContractModelArtifact;
  source_links: SourceLinksArtifact;
  trust_report: TrustSupportArtifact;
  contract_prolog?: string | null;
  alignment_issues: OnboardingAlignmentIssue[];
  ambiguity_issues: OnboardingAmbiguityIssue[];
  disambiguation_events: OnboardingDisambiguationEvent[];
}

export interface OnboardingJobResponse {
  job_id: string;
  status: "pending" | "completed" | "failed";
  source_id: string;
  source_name: string;
  file_count: number;
  created_at: string;
  completed_at?: string | null;
  artifact_directory: string;
  contracts: OnboardedContractArtifact[];
  message?: string | null;
  governed_mode: boolean;
  ontology_bootstrap_job_id?: string | null;
  alignment_report_path?: string | null;
  ambiguity_report_path?: string | null;
  disambiguation_log_path?: string | null;
  alignment_issues: OnboardingAlignmentIssue[];
  ambiguity_issues: OnboardingAmbiguityIssue[];
  disambiguation_events: OnboardingDisambiguationEvent[];
}

export interface BaseOntologyRecord {
  ontology_id: string;
  name: string;
  version: string;
  description: string;
  path: string;
  format: string;
  created_from: string;
  notes: string[];
}

export interface FormalOntologyListResponse {
  ontologies: BaseOntologyRecord[];
}

export interface BaseOntologyDocument {
  record: BaseOntologyRecord;
  content: string;
}

export type OntologySelectionStrategy = "coverage_and_diversity" | "largest_contracts";

export interface GoldContractCandidate {
  contract_id: string;
  score: number;
  reasons: string[];
}

export interface OntologyBootstrapSummary {
  bootstrap_id: string;
  base_ontology_id: string;
  selected_gold_contract_ids: string[];
  allowed_metadata_keys: string[];
  allowed_fact_types: string[];
  canonical_entity_labels: string[];
  canonical_relation_types: string[];
  canonical_condition_predicates: string[];
}

export interface ClarificationPrompt {
  prompt_id: string;
  category: string;
  question: string;
  why_ambiguous: string;
  options: string[];
  recommended_option?: string | null;
  source_stage: string;
  policy_key?: string | null;
  formal_rule?: string | null;
  affected_stages: string[];
  expected_after_state?: string | null;
  status: "open" | "resolved";
  resolved_by_commitment_id?: string | null;
}

export interface ClarificationCycleJobResponse {
  job_id: string;
  status: "pending" | "completed" | "failed";
  session_id: string;
  semantic_requirements_job_id: string;
  semantic_ground_job_id: string;
  created_at: string;
  completed_at?: string | null;
  artifact_directory: string;
  clarification_cycle_path: string;
  prompt_count: number;
  resolved_prompt_count: number;
  prompts: ClarificationPrompt[];
  notes: string[];
}

export interface GenerateOntologyBootstrapRequest {
  onboarding_job_id: string;
  base_ontology_id: string;
  selection_strategy?: OntologySelectionStrategy;
  max_gold_contracts?: number;
}

export interface GenerateOntologyBootstrapJobResponse {
  job_id: string;
  status: "pending" | "completed" | "failed";
  onboarding_job_id: string;
  base_ontology_id: string;
  selected_gold_contract_ids: string[];
  created_at: string;
  completed_at?: string | null;
  artifact_directory: string;
  ontology_bootstrap_path: string;
  ontology_bootstrap_prolog_path: string;
  selection_report_path: string;
  selection_strategy: OntologySelectionStrategy;
  base_ontology_name: string;
  candidates: GoldContractCandidate[];
  frozen_tbox_predicates: string[];
  ontology_bootstrap_payload: Record<string, unknown>;
  ontology_bootstrap_prolog_content: string;
  summary: OntologyBootstrapSummary;
  notes: string[];
}

export interface UfoProjectionEntity {
  entity_id: string;
  entity_type: string;
  source_contract_id: string;
  source_clause_id?: string | null;
  attributes: Record<string, string | number | string[]>;
}

export interface UfoProjectionRelation {
  relation_id: string;
  relation_type: string;
  source_entity_id: string;
  target_entity_id: string;
  source_contract_id: string;
  source_clause_id?: string | null;
  rationale?: string | null;
}

export interface GenerateUfoProjectionRequest {
  onboarding_job_id: string;
  ontology_bootstrap_job_id: string;
  base_ontology_id: string;
}

export interface GenerateUfoProjectionJobResponse {
  job_id: string;
  status: "pending" | "completed" | "failed";
  onboarding_job_id: string;
  ontology_bootstrap_job_id: string;
  base_ontology_id: string;
  created_at: string;
  completed_at?: string | null;
  artifact_directory: string;
  ufo_projection_path: string;
  ufo_projection_prolog_path: string;
  mapping_report_path: string;
  entity_count: number;
  entities: UfoProjectionEntity[];
  relations: UfoProjectionRelation[];
  mapping_report: Record<string, unknown>;
  ufo_projection_prolog_content: string;
  notes: string[];
}

export interface SemanticGroundLink {
  link_id: string;
  criterion_id: string;
  question_id: string;
  concept_ids: string[];
  evidence_ids: string[];
  support_type: string;
  satisfied_condition_ids: string[];
  missing_condition_ids: string[];
  contradictory_condition_ids: string[];
  grounding_verdict: string;
  closure_status: "closed" | "open_gap" | "closed_with_commitment";
  gap_ids: string[];
  policy_item_keys: string[];
}

export interface SemanticGroundConditionAssessment {
  condition_id: string;
  criterion_id: string;
  predicate: string;
  expected_value: string;
  status: string;
  assessment_basis: string;
  matched_evidence_ids: string[];
  matched_terms: string[];
  explanation: string;
  policy_item_key?: string | null;
}

export interface SemanticGroundGap {
  gap_id: string;
  criterion_id: string;
  gap_type: "threshold_gap" | "equivalence_gap" | "conflict_gap" | "evidence_gap" | "formalization_gap";
  severity: "low" | "medium" | "high";
  description: string;
  why_it_blocks_closure: string;
  needs_user_input: boolean;
  policy_key?: string | null;
  suggested_question?: string | null;
  suggested_options: string[];
  recommended_option?: string | null;
  expected_after_state?: string | null;
  affected_stages: string[];
}

export interface SemanticGroundAmbiguity {
  ambiguity_id: string;
  category: string;
  question: string;
  why_ambiguous: string;
  options: string[];
  recommended_option?: string | null;
  needs_user_input: boolean;
  source_stage: string;
}

export interface GenerateSemanticGroundRequest {
  session_id?: string | null;
  semantic_requirements_job_id: string;
  semantic_bridge_job_id: string;
  knowledge_base_id: string;
  ontology_bootstrap_job_id: string;
  ufo_projection_job_id: string;
}

export interface DomainPolicyItem {
  policy_key: string;
  label: string;
  description: string;
  resolution_kind: string;
  selected_option: string;
  allowed_options: string[];
  formal_rule: string;
  source: string;
  rationale?: string | null;
}

export interface DomainPolicySnapshot {
  profile_id: string;
  profile_name: string;
  profile_version: string;
  domain: string;
  items: DomainPolicyItem[];
  commitments_applied: number;
  notes: string[];
}

export interface GenerateSemanticGroundJobResponse {
  job_id: string;
  status: "pending" | "completed" | "failed";
  session_id?: string | null;
  semantic_requirements_job_id: string;
  semantic_bridge_job_id: string;
  knowledge_base_id: string;
  ontology_bootstrap_job_id: string;
  ufo_projection_job_id: string;
  created_at: string;
  completed_at?: string | null;
  artifact_directory: string;
  semantic_ground_path: string;
  semantic_ground_prolog_path: string;
  semantic_ground_report_path: string;
  link_count: number;
  links: SemanticGroundLink[];
  condition_assessments: SemanticGroundConditionAssessment[];
  gaps: SemanticGroundGap[];
  ambiguities: SemanticGroundAmbiguity[];
  policy_snapshot?: DomainPolicySnapshot | null;
  closure_status: "closed" | "open_gap" | "closed_with_commitment";
  semantic_ground_report: Record<string, unknown>;
  semantic_ground_prolog_content: string;
  notes: string[];
}

export interface SemanticRequirementConcept {
  concept_id: string;
  label: string;
  description: string;
  source: string;
  confidence: number;
}

export interface SemanticNeedEntity {
  entity_id: string;
  label: string;
  entity_type: string;
  source: string;
  confidence: number;
  qualifiers: string[];
  mentions: string[];
}

export interface SemanticNeedRelation {
  relation_id: string;
  relation_type: string;
  source_entity_id: string;
  target_entity_id: string;
  source: string;
  confidence: number;
  rationale?: string | null;
}

export interface SemanticNeedCondition {
  condition_id: string;
  label: string;
  condition_kind: string;
  subject_entity_ids: string[];
  predicate: string;
  expected_value: string;
  source: string;
  truth_requirement: string;
  evidence_requirement: string;
  confidence: number;
  related_concept_ids: string[];
}

export interface SemanticNeedAmbiguity {
  ambiguity_id: string;
  category: string;
  question: string;
  why_ambiguous: string;
  options: string[];
  recommended_option?: string | null;
  needs_user_input: boolean;
}

export interface SemanticRequirementQuestion {
  question_id: string;
  question: string;
  intent: string;
  source: string;
  target_entity_ids: string[];
  target_relation_ids: string[];
  target_condition_ids: string[];
}

export interface SemanticRequirementsRequest {
  session_id: string;
  onboarding_job_id: string;
}

export interface SemanticRequirementsJobResponse {
  job_id: string;
  status: "pending" | "completed" | "failed";
  session_id: string;
  onboarding_job_id: string;
  created_at: string;
  completed_at?: string | null;
  artifact_directory: string;
  semantic_requirements_path: string;
  concept_count: number;
  question_count: number;
  concepts: SemanticRequirementConcept[];
  entities: SemanticNeedEntity[];
  relations: SemanticNeedRelation[];
  conditions: SemanticNeedCondition[];
  ambiguities: SemanticNeedAmbiguity[];
  question_frames: SemanticRequirementQuestion[];
  generic_notes: string[];
  bndes_specific_notes: string[];
  heuristic_notes: string[];
}

export interface SemanticBridgeCriterion {
  criterion_id: string;
  label: string;
  question_id: string;
  intent: string;
  target_concepts: string[];
  target_entity_ids: string[];
  target_relation_ids: string[];
  required_condition_ids: string[];
  evaluation_mode: string;
}

export interface SemanticBridgeSignature {
  criterion_id: string;
  topic_tags: string[];
  action_tags: string[];
  aliases: string[];
  normalized_concepts: string[];
}

export interface SemanticBridgeMapping {
  mapping_id: string;
  question_id: string;
  source_fragment: string;
  mapped_entity_ids: string[];
  mapped_relation_ids: string[];
  mapped_condition_ids: string[];
  unresolved_gaps: string[];
  rationale: string;
}

export interface SemanticBridgeCondition {
  condition_id: string;
  criterion_id: string;
  label: string;
  predicate: string;
  expected_value: string;
  evaluation_rule: string;
  evidence_terms: string[];
}

export interface SemanticBridgeRequest {
  semantic_requirements_job_id: string;
}

export interface SemanticBridgeJobResponse {
  job_id: string;
  status: "pending" | "completed" | "failed";
  semantic_requirements_job_id: string;
  created_at: string;
  completed_at?: string | null;
  artifact_directory: string;
  semantic_bridge_path: string;
  criterion_count: number;
  signature_count: number;
  criteria: SemanticBridgeCriterion[];
  signatures: SemanticBridgeSignature[];
  mappings: SemanticBridgeMapping[];
  conditions: SemanticBridgeCondition[];
  generic_notes: string[];
  bndes_specific_notes: string[];
  heuristic_notes: string[];
}

export interface KnowledgeBaseManifest {
  knowledge_base_id: string;
  created_at: string;
  onboarding_job_id: string;
  semantic_bridge_job_id: string;
  semantic_requirements_job_id: string;
  contract_count: number;
  criterion_count: number;
  evidence_count: number;
  adapter_ids: string[];
  artifact_directory: string;
  knowledge_base_path: string;
}

export interface KnowledgeBaseContract {
  contract_id: string;
  source_path: string;
  source_name: string;
  file_type: string;
  clause_count: number;
  text_length: number;
  matched_criteria: string[];
}

export interface KnowledgeBaseCriterion {
  criterion_id: string;
  label: string;
  question_id: string;
  intent: string;
  target_concepts: string[];
  target_entity_ids: string[];
  target_relation_ids: string[];
  required_condition_ids: string[];
  topic_tags: string[];
  action_tags: string[];
  aliases: string[];
  evidence_count: number;
  contract_ids: string[];
}

export interface KnowledgeBaseEvidence {
  evidence_id: string;
  criterion_id: string;
  contract_id: string;
  clause_id: string;
  clause_title: string;
  source_path: string;
  source_name: string;
  evidence_excerpt: string;
  matched_terms: string[];
}

export interface KnowledgeBaseDocument {
  manifest: KnowledgeBaseManifest;
  contracts: KnowledgeBaseContract[];
  criteria: KnowledgeBaseCriterion[];
  evidences: KnowledgeBaseEvidence[];
  notes: string[];
}

export interface GenerateKnowledgeBaseRequest {
  onboarding_job_id: string;
  semantic_bridge_job_id: string;
}

export interface GenerateKnowledgeBaseJobResponse {
  job_id: string;
  status: "pending" | "completed" | "failed";
  onboarding_job_id: string;
  semantic_bridge_job_id: string;
  semantic_requirements_job_id: string;
  created_at: string;
  completed_at?: string | null;
  artifact_directory: string;
  knowledge_base_id: string;
  knowledge_base_path: string;
  contract_count: number;
  criterion_count: number;
  evidence_count: number;
  manifest: KnowledgeBaseManifest;
  contracts: KnowledgeBaseContract[];
  criteria: KnowledgeBaseCriterion[];
  evidences: KnowledgeBaseEvidence[];
  notes: string[];
}

export interface CompetencyQuestionArtifact {
  question_id: string;
  question: string;
  intent: string;
  criterion_id: string;
  source_question_id?: string | null;
  target_concepts: string[];
  target_entity_ids: string[];
  target_relation_ids: string[];
  required_condition_ids: string[];
  contracts_covered: string[];
  evidence_count: number;
  source_artifacts: string[];
}

export interface GenerateCompetencyQuestionsRequest {
  knowledge_base_id: string;
}

export interface GenerateCompetencyQuestionsJobResponse {
  job_id: string;
  status: "pending" | "completed" | "failed";
  knowledge_base_id: string;
  onboarding_job_id: string;
  semantic_requirements_job_id: string;
  semantic_bridge_job_id: string;
  created_at: string;
  completed_at?: string | null;
  artifact_directory: string;
  competency_questions_path: string;
  question_count: number;
  questions: CompetencyQuestionArtifact[];
  generic_notes: string[];
  bndes_specific_notes: string[];
  heuristic_notes: string[];
}

export interface AnswerEvidenceArtifact {
  evidence_id: string;
  contract_id: string;
  clause_id: string;
  clause_title: string;
  source_path: string;
  source_name: string;
  evidence_excerpt: string;
}

export interface GeneratedAnswerArtifact {
  answer_id: string;
  question_id: string;
  question: string;
  criterion_id: string;
  answer_status: "supported" | "partial" | "insufficient";
  user_need_alignment: "direct" | "related" | "background";
  answer_summary: string;
  rationale: string;
  contracts_considered: string[];
  artifacts_used: string[];
  formal_artifacts_used: string[];
  formal_grounding_links: string[];
  formal_rationale?: string | null;
  evidences: AnswerEvidenceArtifact[];
  enriched_answer?: {
    answer_id: string;
    style: EnhancementStyle;
    enhanced_answer: string;
    evidence_explanation: string;
    suggested_next_questions: string[];
    artifact_summary?: string | null;
  } | null;
}

export interface GenerateAnswersRequest {
  knowledge_base_id: string;
  competency_questions_job_id: string;
  session_id: string;
  ontology_bootstrap_job_id?: string | null;
  ufo_projection_job_id?: string | null;
  semantic_ground_job_id?: string | null;
  use_llm_enhancer?: boolean;
  enhancement_style?: EnhancementStyle;
}

export interface GenerateAnswersJobResponse {
  job_id: string;
  status: "pending" | "completed" | "failed";
  knowledge_base_id: string;
  competency_questions_job_id: string;
  session_id: string;
  onboarding_job_id: string;
  semantic_requirements_job_id: string;
  semantic_bridge_job_id: string;
  ontology_bootstrap_job_id?: string | null;
  ufo_projection_job_id?: string | null;
  semantic_ground_job_id?: string | null;
  created_at: string;
  completed_at?: string | null;
  artifact_directory: string;
  answers_path: string;
  enhancement_artifact_path?: string | null;
  answer_count: number;
  llm_enhancement_requested: boolean;
  llm_enhancement_available: boolean;
  llm_enhancement_applied: boolean;
  enhancement_style?: EnhancementStyle | null;
  llm_provider?: string | null;
  llm_model?: string | null;
  answers: GeneratedAnswerArtifact[];
  generic_notes: string[];
  bndes_specific_notes: string[];
  heuristic_notes: string[];
  llm_notes: string[];
}

export interface AskAnswersRequest {
  question: string;
}

export interface AskAnswersResponse {
  question: string;
  deterministic_answer: string;
  displayed_answer: string;
  llm_enhanced_answer?: string | null;
  deterministic_evidence_explanation: string;
  formal_answer_basis?: string | null;
  formal_artifacts_used: string[];
  formal_evidence_explanation?: string | null;
  formal_links_used: string[];
  llm_evidence_explanation?: string | null;
  suggested_next_questions: string[];
  supporting_answer_ids: string[];
  llm_applied: boolean;
  provider?: string | null;
  model?: string | null;
  notes: string[];
}

export interface CompareAnswersRequest {
  question: string;
}

export interface RetrievalOnlyAnswerArtifact {
  answer: string;
  evidence_explanation: string;
  evidence_ids: string[];
  evidence_count: number;
  provider?: string | null;
  model?: string | null;
  notes: string[];
}

export interface FrameworkAnswerArtifact {
  answer: string;
  deterministic_answer: string;
  evidence_explanation: string;
  formal_answer_basis?: string | null;
  formal_artifacts_used: string[];
  formal_links_used: string[];
  supporting_answer_ids: string[];
  llm_applied: boolean;
  provider?: string | null;
  model?: string | null;
  notes: string[];
}

export interface ComparativeAnswerResponse {
  question: string;
  retrieval_only: RetrievalOnlyAnswerArtifact;
  framework: FrameworkAnswerArtifact;
  comparison_focus: string[];
  insight: string;
}

export interface PresetQuestionSetArtifact {
  set_id: string;
  title: string;
  description: string;
  questions: string[];
}

export interface RunComparativeQuestionSetResponse {
  set_id: string;
  title: string;
  description: string;
  question_count: number;
  comparisons: ComparativeAnswerResponse[];
  notes: string[];
}
