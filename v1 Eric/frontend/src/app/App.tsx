import { useEffect, useRef, useState } from "react";

import {
  askAnswersQuestion,
  compareAnswersQuestion,
  createSession,
  fetchProviders,
  getBaseOntology,
  getCompetencyQuestionsJob,
  getConfiguredApiTargets,
  getComparativeQuestionSet,
  getOnboardingContractDetail,
  getOntologyBootstrapJob,
  getSemanticBridgeJob,
  getSemanticGroundJob,
  getSemanticRequirementsJob,
  runV2AnswerPipeline,
  runV2FormalPipeline,
  runV2GovernedOnboardingPipeline,
  runV2OnboardingPipeline,
  runV2SemanticPipeline,
  saveClarificationCommitment,
  listBaseOntologies,
  runComparativeQuestionSet,
  startAnswersGeneration,
  startClarificationCycle,
  startOntologyBootstrapGeneration,
  startSemanticGroundGeneration,
  uploadSourceFiles,
} from "../lib/api";
import type {
  AskAnswersResponse,
  BaseOntologyDocument,
  ClarificationCycleJobResponse,
  ClauseArtifact,
  ComparativeAnswerResponse,
  FormalOntologyListResponse,
  GenerateAnswersJobResponse,
  GenerateCompetencyQuestionsJobResponse,
  GenerateKnowledgeBaseJobResponse,
  GenerateOntologyBootstrapJobResponse,
  GenerateSemanticGroundJobResponse,
  GenerateUfoProjectionJobResponse,
  OnboardingContractDetailResponse,
  OnboardingJobResponse,
  PresetQuestionSetArtifact,
  ProviderOption,
  RunComparativeQuestionSetResponse,
  SemanticBridgeJobResponse,
  SemanticRequirementsJobResponse,
  SessionCreateResponse,
  SourceRecord,
} from "../lib/schemas";

type StepId =
  | "configuration"
  | "onboarding-structural"
  | "ontology-bootstrap"
  | "onboarding-governed"
  | "ufo-projection"
  | "requirements"
  | "semantic-bridge"
  | "knowledge-base"
  | "semantic-ground"
  | "competency-questions"
  | "answers"
  | "qna";

type StepState = {
  status: "pending" | "running" | "completed" | "error";
  message?: string;
};

type StepDefinition = {
  id: StepId;
  number: string;
  label: string;
  role: "Primary" | "Formal" | "Interactive";
  summary: string;
  automated: boolean;
};

const PROVIDER_MODEL_OPTIONS: Record<"openai" | "gemini" | "anthropic", string[]> = {
  openai: ["gpt-5.4", "gpt-5.4-mini", "gpt-5.4-nano"],
  gemini: ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.5-flash-lite"],
  anthropic: ["claude-3-5-sonnet-latest", "claude-3-5-haiku-latest", "claude-3-5-haiku-20241022"],
};

const STEPS: StepDefinition[] = [
  { id: "configuration", number: "01", label: "Initial setup", role: "Primary", summary: "Session, files, API key, and the case base ontology.", automated: true },
  { id: "onboarding-structural", number: "02", label: "Structural onboarding", role: "Primary", summary: "Document reading, clause extraction, and basic artifacts.", automated: true },
  { id: "ontology-bootstrap", number: "03", label: "Ontology bootstrap", role: "Formal", summary: "Automatic gold-contract selection and case-specific TBox freezing.", automated: true },
  { id: "onboarding-governed", number: "04", label: "Governed onboarding", role: "Formal", summary: "Bootstrap-guided rereading, alignment, and LLM disambiguation.", automated: true },
  { id: "ufo-projection", number: "05", label: "UFO projection", role: "Formal", summary: "Explicit projection of the contracts onto the fixed UFO ontology in v1.", automated: true },
  { id: "requirements", number: "06", label: "Requirements", role: "Primary", summary: "Concepts and question frames extracted from the need and the contracts.", automated: true },
  { id: "semantic-bridge", number: "07", label: "Semantic bridge", role: "Primary", summary: "Reusable criteria, signatures, and semantic cues.", automated: true },
  { id: "knowledge-base", number: "08", label: "Knowledge base", role: "Primary", summary: "Contracts, criteria, and evidence consolidated into one KB.", automated: true },
  { id: "semantic-ground", number: "09", label: "Semantic ground", role: "Formal", summary: "Formal grounding connecting the bridge, KB, bootstrap, UFO, and evidence.", automated: true },
  { id: "competency-questions", number: "10", label: "Competency questions", role: "Primary", summary: "Operational questions derived directly from the knowledge base.", automated: true },
  { id: "answers", number: "11", label: "Answers", role: "Primary", summary: "Deterministic framework answers with formal and evidential support.", automated: true },
  { id: "qna", number: "12", label: "Q&A", role: "Interactive", summary: "Free-form case questions using the deterministic base with the LLM as an enhancer.", automated: false },
];

const INITIAL_STEP_STATE: Record<StepId, StepState> = {
  configuration: { status: "pending" },
  "onboarding-structural": { status: "pending" },
  "ontology-bootstrap": { status: "pending" },
  "onboarding-governed": { status: "pending" },
  "ufo-projection": { status: "pending" },
  requirements: { status: "pending" },
  "semantic-bridge": { status: "pending" },
  "knowledge-base": { status: "pending" },
  "semantic-ground": { status: "pending" },
  "competency-questions": { status: "pending" },
  answers: { status: "pending" },
  qna: { status: "pending" },
};

function formatDate(value?: string | null): string {
  if (!value) return "Not available yet";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("en-US");
}

function prettyJson(value: unknown): string {
  return JSON.stringify(value, null, 2);
}

function readError(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "An unexpected error occurred.";
}

function truncate(value: string, max = 180): string {
  if (value.length <= max) return value;
  return `${value.slice(0, max)}...`;
}

function translateStatus(status: StepState["status"]): string {
  if (status === "running") return "Running";
  if (status === "completed") return "Completed";
  if (status === "error") return "Error";
  return "Pending";
}

function stepTitle(stepId: StepId): string {
  return STEPS.find((step) => step.id === stepId)?.label ?? "Step";
}

function stepDescription(stepId: StepId): string {
  return STEPS.find((step) => step.id === stepId)?.summary ?? "";
}

function describeResolutionMode(mode: "auto" | "assistive" | "strict"): string {
  if (mode === "assistive") return "User-assisted";
  if (mode === "strict") return "Strict mode";
  return "Resolved automatically";
}

function formatResolutionCount(count: number): string {
  return count === 1 ? "1 resolution recorded" : `${count} resolutions recorded`;
}

export function App() {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [providers, setProviders] = useState<ProviderOption[]>([]);
  const [ontologies, setOntologies] = useState<FormalOntologyListResponse["ontologies"]>([]);
  const [baseOntologyId, setBaseOntologyId] = useState("ufo_service_contract_v2");
  const [baseOntologyDocument, setBaseOntologyDocument] = useState<BaseOntologyDocument | null>(null);
  const [provider, setProvider] = useState<"openai" | "gemini" | "anthropic">("openai");
  const [llmModel, setLlmModel] = useState("gpt-5.4");
  const [apiKey, setApiKey] = useState("");
  const [caseName, setCaseName] = useState("BNDES end-to-end validation");
  const [userNeed, setUserNeed] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const [activeStep, setActiveStep] = useState<StepId>("configuration");
  const [stepStates, setStepStates] = useState<Record<StepId, StepState>>(INITIAL_STEP_STATE);
  const [statusMessage, setStatusMessage] = useState("Fill in the initial setup and click Start to run the full pipeline.");
  const [globalError, setGlobalError] = useState<string | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [isRunningPipeline, setIsRunningPipeline] = useState(false);
  const [isAskingQuestion, setIsAskingQuestion] = useState(false);
  const [session, setSession] = useState<SessionCreateResponse | null>(null);
  const [source, setSource] = useState<SourceRecord | null>(null);
  const [onboardingStructural, setOnboardingStructural] = useState<OnboardingJobResponse | null>(null);
  const [ontologyBootstrap, setOntologyBootstrap] = useState<GenerateOntologyBootstrapJobResponse | null>(null);
  const [onboardingGoverned, setOnboardingGoverned] = useState<OnboardingJobResponse | null>(null);
  const [ufoProjection, setUfoProjection] = useState<GenerateUfoProjectionJobResponse | null>(null);
  const [requirementsJob, setRequirementsJob] = useState<SemanticRequirementsJobResponse | null>(null);
  const [semanticBridgeJob, setSemanticBridgeJob] = useState<SemanticBridgeJobResponse | null>(null);
  const [knowledgeBaseJob, setKnowledgeBaseJob] = useState<GenerateKnowledgeBaseJobResponse | null>(null);
  const [semanticGroundJob, setSemanticGroundJob] = useState<GenerateSemanticGroundJobResponse | null>(null);
  const [clarificationCycleJob, setClarificationCycleJob] = useState<ClarificationCycleJobResponse | null>(null);
  const [competencyQuestionsJob, setCompetencyQuestionsJob] = useState<GenerateCompetencyQuestionsJobResponse | null>(null);
  const [answersJob, setAnswersJob] = useState<GenerateAnswersJobResponse | null>(null);
  const [structuralDetail, setStructuralDetail] = useState<OnboardingContractDetailResponse | null>(null);
  const [governedDetail, setGovernedDetail] = useState<OnboardingContractDetailResponse | null>(null);
  const [selectedStructuralContractId, setSelectedStructuralContractId] = useState<string | null>(null);
  const [selectedGovernedContractId, setSelectedGovernedContractId] = useState<string | null>(null);
  const [qnaQuestion, setQnaQuestion] = useState("");
  const [qnaResponses, setQnaResponses] = useState<AskAnswersResponse[]>([]);
  const [comparativeQuestionSet, setComparativeQuestionSet] = useState<PresetQuestionSetArtifact | null>(null);
  const [comparativeSingleResponse, setComparativeSingleResponse] = useState<ComparativeAnswerResponse | null>(null);
  const [comparativeBatchResponse, setComparativeBatchResponse] = useState<RunComparativeQuestionSetResponse | null>(null);
  const [isRunningComparativeQuestion, setIsRunningComparativeQuestion] = useState(false);
  const [isRunningComparativeBatch, setIsRunningComparativeBatch] = useState(false);
  const [expandedKeys, setExpandedKeys] = useState<Record<string, boolean>>({});
  const [showOntologyModal, setShowOntologyModal] = useState(false);
  const apiTargets = getConfiguredApiTargets();

  useEffect(() => {
    async function loadInitialData() {
      try {
        const [providerItems, ontologyResponse, questionSet] = await Promise.all([fetchProviders(), listBaseOntologies(), getComparativeQuestionSet()]);
        setProviders(providerItems);
        if (providerItems.length > 0) {
          setProvider(providerItems[0].id);
          setLlmModel(PROVIDER_MODEL_OPTIONS[providerItems[0].id][0]);
        }
        setOntologies(ontologyResponse.ontologies);
        setComparativeQuestionSet(questionSet);
        if (ontologyResponse.ontologies.length > 0) {
          const preferred = ontologyResponse.ontologies.find((item) => item.ontology_id === "ufo_service_contract_v2") ?? ontologyResponse.ontologies[0];
          setBaseOntologyId(preferred.ontology_id);
        }
      } catch (error) {
        setGlobalError(readError(error));
      }
    }
    void loadInitialData();
  }, []);

  useEffect(() => {
    if (!baseOntologyId) return;
    async function loadOntology() {
      try {
        setBaseOntologyDocument(await getBaseOntology(baseOntologyId));
      } catch (error) {
        setGlobalError(readError(error));
      }
    }
    void loadOntology();
  }, [baseOntologyId]);

  useEffect(() => {
    const models = PROVIDER_MODEL_OPTIONS[provider];
    if (models && !models.includes(llmModel)) {
      setLlmModel(models[0]);
    }
  }, [provider, llmModel]);

  useEffect(() => {
    if (!onboardingStructural?.contracts.length) return;
    const contractId = selectedStructuralContractId ?? onboardingStructural.contracts[0].contract_id;
    setSelectedStructuralContractId(contractId);
    void getOnboardingContractDetail(onboardingStructural.job_id, contractId)
      .then((detail) => {
        setStructuralDetail(detail);
        setDetailError(null);
      })
      .catch((error) => setDetailError(readError(error)));
  }, [onboardingStructural, selectedStructuralContractId]);

  useEffect(() => {
    if (!onboardingGoverned?.contracts.length) return;
    const contractId = selectedGovernedContractId ?? onboardingGoverned.contracts[0].contract_id;
    setSelectedGovernedContractId(contractId);
    void getOnboardingContractDetail(onboardingGoverned.job_id, contractId)
      .then((detail) => {
        setGovernedDetail(detail);
        setDetailError(null);
      })
      .catch((error) => setDetailError(readError(error)));
  }, [onboardingGoverned, selectedGovernedContractId]);

  function updateStep(stepId: StepId, status: StepState["status"], message?: string) {
    setStepStates((current) => ({ ...current, [stepId]: { status, message } }));
  }

  function handleFilesSelected(list: FileList | null) {
    if (!list) return;
    setFiles(Array.from(list).filter((file) => [".txt", ".pdf"].some((extension) => file.name.toLowerCase().endsWith(extension))));
  }

  function resetPipelineArtifacts() {
    setStepStates(INITIAL_STEP_STATE);
    setGlobalError(null);
    setDetailError(null);
    setSession(null);
    setSource(null);
    setOnboardingStructural(null);
    setOntologyBootstrap(null);
    setOnboardingGoverned(null);
    setUfoProjection(null);
    setRequirementsJob(null);
    setSemanticBridgeJob(null);
    setKnowledgeBaseJob(null);
    setSemanticGroundJob(null);
    setClarificationCycleJob(null);
    setCompetencyQuestionsJob(null);
    setAnswersJob(null);
    setStructuralDetail(null);
    setGovernedDetail(null);
    setSelectedStructuralContractId(null);
    setSelectedGovernedContractId(null);
    setExpandedKeys({});
    setQnaQuestion("");
    setQnaResponses([]);
  }

  function toggleExpanded(key: string) {
    setExpandedKeys((current) => ({ ...current, [key]: !current[key] }));
  }

  async function runPipeline() {
    if (!userNeed.trim() || files.length === 0 || !baseOntologyId) {
      setGlobalError("Fill in the user need, add files, and select the base ontology before starting.");
      setActiveStep("configuration");
      return;
    }
    resetPipelineArtifacts();
    setIsRunningPipeline(true);
    let currentStep: StepId = "configuration";
    try {
      setStatusMessage("Creating the case session and registering the uploaded files.");
      updateStep("configuration", "running");
      const createdSession = await createSession({
        provider,
        api_key: apiKey,
        llm_model: apiKey.trim() ? llmModel : undefined,
        case_name: caseName,
        user_information_needs: userNeed,
      });
      const uploadedSource = await uploadSourceFiles(files, caseName || "Case uploaded manually");
      setSession(createdSession);
      setSource(uploadedSource.source);
      updateStep(
        "configuration",
        "completed",
        `Session, files, and base ontology are ready. Main pipeline: ${apiTargets.v2}.`,
      );

      currentStep = "onboarding-structural";
      setActiveStep(currentStep);
      setStatusMessage("Running structural onboarding through the v2 pipeline API.");
      updateStep(currentStep, "running");
      const structural = await runV2OnboardingPipeline({
        source_id: uploadedSource.source.source_id,
        file_paths: uploadedSource.source.selected_file_paths,
        session_id: createdSession.session_id,
        use_llm_disambiguation: Boolean(apiKey.trim()),
        disambiguation_mode: "auto",
      });
      setOnboardingStructural(structural);
      updateStep(
        "onboarding-structural",
        "completed",
        `${structural.contracts.reduce((total, item) => total + item.clause_count, 0)} clauses detected via v2.`,
      );

      currentStep = "onboarding-governed";
      setActiveStep(currentStep);
      setStatusMessage("Running governed onboarding through the v2 pipeline API.");
      updateStep("ontology-bootstrap", "running");
      updateStep(currentStep, "running");
      const governed = await runV2GovernedOnboardingPipeline({
        source_id: uploadedSource.source.source_id,
        file_paths: uploadedSource.source.selected_file_paths,
        session_id: createdSession.session_id,
        base_ontology_id: baseOntologyId,
        selection_strategy: "coverage_and_diversity",
        max_gold_contracts: 3,
        use_llm_disambiguation: Boolean(apiKey.trim()),
        disambiguation_mode: "auto",
      });
      const bootstrap = governed.ontology_bootstrap_job_id
        ? await getOntologyBootstrapJob(governed.ontology_bootstrap_job_id)
        : await startOntologyBootstrapGeneration({
            onboarding_job_id: structural.job_id,
            base_ontology_id: baseOntologyId,
            selection_strategy: "coverage_and_diversity",
            max_gold_contracts: 3,
          });
      setOntologyBootstrap(bootstrap);
      setOnboardingGoverned(governed);
      updateStep(
        "ontology-bootstrap",
        "completed",
        `${bootstrap.selected_gold_contract_ids.length} gold contract(s) selected.`,
      );
      updateStep("onboarding-governed", "completed", `${governed.alignment_issues.length} alignment issue(s) and ${governed.ambiguity_issues.length} ambiguity(ies).`);

      currentStep = "ufo-projection";
      setActiveStep(currentStep);
      setStatusMessage("Generating the UFO projection through the v2 pipeline API.");
      updateStep(currentStep, "running");
      const ufo = await runV2FormalPipeline({
        onboarding_job_id: governed.job_id,
        ontology_bootstrap_job_id: bootstrap.job_id,
        base_ontology_id: baseOntologyId,
      });
      setUfoProjection(ufo);
      updateStep("ufo-projection", "completed", `${ufo.entity_count} formalized entit${ufo.entity_count === 1 ? "y" : "ies"}.`);

      currentStep = "knowledge-base";
      setActiveStep(currentStep);
      setStatusMessage("Generating the semantic chain through the v2 pipeline API.");
      updateStep("requirements", "running");
      updateStep("semantic-bridge", "running");
      updateStep(currentStep, "running");
      const kb = await runV2SemanticPipeline({
        session_id: createdSession.session_id,
        onboarding_job_id: governed.job_id,
      });
      const requirements = await getSemanticRequirementsJob(kb.semantic_requirements_job_id);
      const bridge = await getSemanticBridgeJob(kb.semantic_bridge_job_id);
      setRequirementsJob(requirements);
      setSemanticBridgeJob(bridge);
      setKnowledgeBaseJob(kb);
      updateStep("requirements", "completed", `${requirements.question_count} question frame(s) generated.`);
      updateStep("semantic-bridge", "completed", `${bridge.criterion_count} criterion/criteria persisted.`);
      updateStep("knowledge-base", "completed", `${kb.evidence_count} evidence item(s) consolidated in the KB.`);

      currentStep = "answers";
      setActiveStep(currentStep);
      setStatusMessage("Generating the answer chain through the v2 pipeline API.");
      updateStep("semantic-ground", "running");
      updateStep("competency-questions", "running");
      updateStep(currentStep, "running");
      const answers = await runV2AnswerPipeline({
        knowledge_base_id: kb.knowledge_base_id,
        session_id: createdSession.session_id,
        ontology_bootstrap_job_id: bootstrap.job_id,
        ufo_projection_job_id: ufo.job_id,
        semantic_requirements_job_id: requirements.job_id,
        semantic_bridge_job_id: bridge.job_id,
        use_llm_enhancer: false,
        enhancement_style: "detailed",
      });
      const competency = await getCompetencyQuestionsJob(answers.competency_questions_job_id);
      const ground = answers.semantic_ground_job_id
        ? await getSemanticGroundJob(answers.semantic_ground_job_id)
        : await startSemanticGroundGeneration({
            session_id: createdSession.session_id,
            semantic_requirements_job_id: requirements.job_id,
            semantic_bridge_job_id: bridge.job_id,
            knowledge_base_id: kb.knowledge_base_id,
            ontology_bootstrap_job_id: bootstrap.job_id,
            ufo_projection_job_id: ufo.job_id,
          });
      setCompetencyQuestionsJob(competency);
      setSemanticGroundJob(ground);
      setAnswersJob(answers);
      updateStep("semantic-ground", "completed", `${ground.link_count} formal link(s) generated.`);
      updateStep("competency-questions", "completed", `${competency.question_count} competency question(s) generated.`);
      updateStep("answers", "completed", `${answers.answer_count} base answer(s) computed.`);
      const clarificationCycle = await startClarificationCycle({
        session_id: createdSession.session_id,
        semantic_requirements_job_id: requirements.job_id,
        semantic_ground_job_id: ground.job_id,
      });
      setClarificationCycleJob(clarificationCycle);
      setStatusMessage("The automatic pipeline is complete. The Q&A step now uses the deterministic base and the LLM only as an enhancer.");
      setActiveStep("qna");
    } catch (error) {
      const message = readError(error);
      setGlobalError(message);
      setStatusMessage("The pipeline stopped. Open the failed step to inspect the reason.");
      updateStep(currentStep, "error", message);
      setActiveStep(currentStep);
    } finally {
      setIsRunningPipeline(false);
    }
  }

  async function handleAskQuestion() {
    if (!answersJob || !qnaQuestion.trim()) return;
    setIsAskingQuestion(true);
    try {
      const response = await askAnswersQuestion(answersJob.job_id, { question: qnaQuestion.trim() });
      setQnaResponses((current) => [response, ...current]);
      setQnaQuestion("");
      updateStep("qna", "completed", "Free-form questions answered with an explainable foundation.");
    } catch (error) {
      setGlobalError(readError(error));
    } finally {
      setIsAskingQuestion(false);
    }
  }

  async function handleCompareQuestion() {
    if (!answersJob || !qnaQuestion.trim()) return;
    setIsRunningComparativeQuestion(true);
    try {
      const response = await compareAnswersQuestion(answersJob.job_id, { question: qnaQuestion.trim() });
      setComparativeSingleResponse(response);
      updateStep("qna", "completed", "The final Q&A comparison is ready.");
    } catch (error) {
      setGlobalError(readError(error));
    } finally {
      setIsRunningComparativeQuestion(false);
    }
  }

  async function handleRunComparativeBatch() {
    if (!answersJob) return;
    setIsRunningComparativeBatch(true);
    try {
      const response = await runComparativeQuestionSet(answersJob.job_id);
      setComparativeBatchResponse(response);
      updateStep("qna", "completed", "The preset information-versus-knowledge comparison set is ready.");
    } catch (error) {
      setGlobalError(readError(error));
    } finally {
      setIsRunningComparativeBatch(false);
    }
  }

  const automatedSteps = STEPS.filter((step) => step.automated);
  const completedAutomatedSteps = automatedSteps.filter((step) => stepStates[step.id].status === "completed").length;

  return (
    <div className={`app-shell ${activeStep === "configuration" ? "is-configuration" : ""}`}>
      <aside className="shell-panel shell-sidebar">
        <div className="shell-brand">
          <h1 className="shell-title">Semantic Knowledge</h1>
        </div>
        <div className="shell-summary-hero">
          <strong>{completedAutomatedSteps}/{automatedSteps.length}</strong>
          <span>automated steps completed</span>
        </div>
        <div className="stepper">
          {STEPS.map((step) => {
            const state = stepStates[step.id];
            return (
              <button
                key={step.id}
                type="button"
                className={["stepper-button", activeStep === step.id ? "is-active" : "", state.status === "completed" ? "is-complete" : "", state.status === "error" ? "is-error" : ""].filter(Boolean).join(" ")}
                onClick={() => setActiveStep(step.id)}
              >
                <span className="stepper-chip-row">
                  <span className="step-number">{step.number}</span>
                  <span className={`pill pill-status-${state.status}`}>{translateStatus(state.status)}</span>
                </span>
                <span className="stepper-label">{step.label}</span>
                <span className="stepper-meta">{step.summary}</span>
              </button>
            );
          })}
        </div>
      </aside>

      <main className="shell-panel shell-main">
        <div className="page">
          <header className="page-header">
            <p className="page-eyebrow">{activeStep === "configuration" ? "New case" : "Current step"}</p>
            <h2 className="page-title">{activeStep === "configuration" ? "Start here" : stepTitle(activeStep)}</h2>
            <p className="page-description">{activeStep === "configuration" ? "Add the documents, describe the case context, and start the analysis." : "Review the outcome of this step and open the artifacts whenever you want to inspect the details."}</p>
            <div className="status-banner is-neutral">
              <strong>Current status:</strong> {statusMessage}
            </div>
            {globalError ? <div className="status-banner is-danger">{globalError}</div> : null}
          </header>

          <div className="page-grid">
            {activeStep === "configuration" ? (
              <section className="card configuration-card">
                <div className="card-header">
                  <h3 className="card-title">Prepare the run</h3>
                  <p className="card-subtitle">
                    Gather the context, documents, and LLM model before starting the analysis.
                  </p>
                </div>
                <div className="page-grid hero-split">
                  <div className="form-grid">
                    <label className="field">
                      <span className="field-label">Provider</span>
                      <select className="select" value={provider} onChange={(event) => setProvider(event.target.value as "openai" | "gemini" | "anthropic")}>
                        {providers.map((item) => (
                          <option key={item.id} value={item.id}>{item.label}</option>
                        ))}
                      </select>
                    </label>
                    <label className="field">
                      <span className="field-label">Model</span>
                      <select className="select" value={llmModel} onChange={(event) => setLlmModel(event.target.value)}>
                        {PROVIDER_MODEL_OPTIONS[provider].map((model) => (
                          <option key={model} value={model}>{model}</option>
                        ))}
                      </select>
                    </label>
                    <label className="field">
                      <span className="field-label">API key</span>
                      <input className="input" type="password" value={apiKey} onChange={(event) => setApiKey(event.target.value)} placeholder="Used in LLM-assisted onboarding and Q&A" />
                    </label>
                    <label className="field">
                      <span className="field-label">Case name</span>
                      <input className="input" value={caseName} onChange={(event) => setCaseName(event.target.value)} />
                    </label>
                    <label className="field">
                      <span className="field-label">Fixed base ontology</span>
                      <select className="select" value={baseOntologyId} onChange={(event) => setBaseOntologyId(event.target.value)}>
                        {ontologies.map((item) => (
                          <option key={item.ontology_id} value={item.ontology_id}>{item.name}</option>
                        ))}
                      </select>
                    </label>
                    <label className="field">
                      <span className="field-label">User information needs</span>
                      <textarea className="textarea" value={userNeed} onChange={(event) => setUserNeed(event.target.value)} placeholder="Paste the full user need here." />
                    </label>
                    <div
                      className={`dropzone ${dragActive ? "is-active" : ""}`}
                      onDragEnter={(event) => { event.preventDefault(); setDragActive(true); }}
                      onDragOver={(event) => { event.preventDefault(); setDragActive(true); }}
                      onDragLeave={(event) => { event.preventDefault(); setDragActive(false); }}
                      onDrop={(event) => { event.preventDefault(); setDragActive(false); handleFilesSelected(event.dataTransfer.files); }}
                    >
                      <div className="dropzone-copy">
                        <strong className="dropzone-title">Drop the documents here</strong>
                        <span className="dropzone-subtitle">TXT and PDF. You can also choose the files manually.</span>
                        <strong>Add the case documents</strong>
                        <span>Uploaded files stay available inside v1 itself.</span>
                      </div>
                      <div className="button-row">
                        <button type="button" className="button-ghost" onClick={() => fileInputRef.current?.click()}>Choose files</button>
                        <button type="button" className="button-primary" onClick={() => void runPipeline()} disabled={isRunningPipeline}>
                          {isRunningPipeline ? "Starting analysis..." : "Start"}
                        </button>
                      </div>
                      {files.length > 0 ? (
                        <div className="file-chip-list">
                          {files.map((file) => (
                            <span key={`${file.name}-${file.size}`} className="file-chip" title={file.name}>{truncate(file.name, 34)}</span>
                          ))}
                        </div>
                      ) : null}
                      <input ref={fileInputRef} hidden type="file" accept=".txt,.pdf" multiple onChange={(event) => handleFilesSelected(event.target.files)} />
                    </div>
                  </div>
                  <div className="page-grid configuration-sidepanel">
                    <article className="info-panel ontology-card">
                      <span className="info-label">Base ontology</span>
                      <strong>{ontologies.find((item) => item.ontology_id === baseOntologyId)?.name ?? "Loading..."}</strong>
                      <p>Open the code only when you want to inspect the formal base.</p>
                      <div className="button-row">
                        <button type="button" className="button-ghost" onClick={() => setShowOntologyModal(true)} disabled={!baseOntologyDocument}>
                          View code
                        </button>
                      </div>
                    </article>
                  </div>
                </div>
              </section>
            ) : null}

            {activeStep === "onboarding-structural" ? <ModernOnboardingStepView title="Structural onboarding" subtitle="First pass over the documents, with clause segmentation and an initial contract Prolog." job={onboardingStructural} detail={structuralDetail} selectedContractId={selectedStructuralContractId} onSelectContract={setSelectedStructuralContractId} expandedKeys={expandedKeys} onToggleExpanded={toggleExpanded} detailError={detailError} /> : null}
            {activeStep === "ontology-bootstrap" ? <OntologyBootstrapStepView job={ontologyBootstrap} /> : null}
            {activeStep === "onboarding-governed" ? <ModernOnboardingStepView title="Governed onboarding" subtitle="Rereading with ontology bootstrap, alignment, and LLM-assisted disambiguation." job={onboardingGoverned} detail={governedDetail} selectedContractId={selectedGovernedContractId} onSelectContract={setSelectedGovernedContractId} expandedKeys={expandedKeys} onToggleExpanded={toggleExpanded} detailError={detailError} highlightGoverned /> : null}
            {activeStep === "ufo-projection" ? <UfoProjectionStepView job={ufoProjection} expandedKeys={expandedKeys} onToggleExpanded={toggleExpanded} /> : null}
            {activeStep === "requirements" ? <RequirementsStepView job={requirementsJob} /> : null}
            {activeStep === "semantic-bridge" ? <SemanticBridgeStepView job={semanticBridgeJob} /> : null}
            {activeStep === "knowledge-base" ? <KnowledgeBaseStepView job={knowledgeBaseJob} governedDetail={governedDetail} expandedKeys={expandedKeys} onToggleExpanded={toggleExpanded} /> : null}
            {activeStep === "semantic-ground" ? <SemanticGroundStepView session={session} setSession={setSession} clarificationJob={clarificationCycleJob} setClarificationJob={setClarificationCycleJob} job={semanticGroundJob} setJob={setSemanticGroundJob} competencyQuestionsJob={competencyQuestionsJob} knowledgeBaseJob={knowledgeBaseJob} ontologyBootstrap={ontologyBootstrap} ufoProjection={ufoProjection} setAnswersJob={setAnswersJob} setQnaResponses={setQnaResponses} expandedKeys={expandedKeys} onToggleExpanded={toggleExpanded} /> : null}
            {activeStep === "competency-questions" ? <CompetencyQuestionsStepView job={competencyQuestionsJob} /> : null}
            {activeStep === "answers" ? <AnswersStepView job={answersJob} /> : null}

            {activeStep === "qna" ? (
              <section className="card">
                <div className="card-header">
                  <h3 className="card-title">Explainable Q&A</h3>
                  <p className="card-subtitle">Ask free-form questions or run the final information-versus-knowledge comparison. The comparison uses the same final question twice: once with retrieval plus LLM only, and once with the full semantic framework.</p>
                </div>
                <div className="form-grid">
                  <label className="field">
                    <span className="field-label">Free-form question</span>
                    <textarea className="textarea compact" value={qnaQuestion} onChange={(event) => setQnaQuestion(event.target.value)} placeholder="Example: Which contracts have high cybersecurity criticality?" />
                  </label>
                  <div className="button-row">
                    <button type="button" className="button-primary" onClick={() => void handleAskQuestion()} disabled={!answersJob || isAskingQuestion || !qnaQuestion.trim()}>
                      {isAskingQuestion ? "Checking..." : "Ask"}
                    </button>
                    <button type="button" className="button-secondary" onClick={() => void handleCompareQuestion()} disabled={!answersJob || isRunningComparativeQuestion || !qnaQuestion.trim() || !(session?.has_api_key)}>
                      {isRunningComparativeQuestion ? "Comparing..." : "Compare retrieval vs framework"}
                    </button>
                    <button type="button" className="button-ghost" onClick={() => void handleRunComparativeBatch()} disabled={!answersJob || isRunningComparativeBatch || !(session?.has_api_key)}>
                      {isRunningComparativeBatch ? "Running preset..." : `Run preset comparison set${comparativeQuestionSet ? ` (${comparativeQuestionSet.questions.length})` : ""}`}
                    </button>
                  </div>
                </div>
                {comparativeQuestionSet ? (
                  <article className="artifact-block">
                    <div className="artifact-header"><h4>{comparativeQuestionSet.title}</h4></div>
                    <p>{comparativeQuestionSet.description}</p>
                    <p className="muted-copy">This preset set is focused only on the final Q/A comparison and is meant to illustrate information versus knowledge construction.</p>
                  </article>
                ) : null}
                {comparativeSingleResponse ? (
                  <ComparativeAnswerCard response={comparativeSingleResponse} title="Single-question comparison" />
                ) : null}
                {comparativeBatchResponse ? (
                  <section className="card nested-card">
                    <div className="card-header">
                      <h3 className="card-title">{comparativeBatchResponse.title}</h3>
                      <p className="card-subtitle">{comparativeBatchResponse.description}</p>
                    </div>
                    <div className="stats-grid">
                      <div className="stat-card"><span className="summary-label">Questions</span><strong>{comparativeBatchResponse.question_count}</strong></div>
                      <div className="stat-card"><span className="summary-label">Comparison scope</span><strong>Final Q&A only</strong></div>
                      <div className="stat-card"><span className="summary-label">Baseline</span><strong>Retrieval + LLM</strong></div>
                      <div className="stat-card"><span className="summary-label">Knowledge side</span><strong>Full framework</strong></div>
                    </div>
                    <div className="page-grid">
                      {comparativeBatchResponse.comparisons.map((comparison, index) => (
                        <ComparativeAnswerCard key={`${comparison.question}-${index}`} response={comparison} title={`Preset question ${index + 1}`} />
                      ))}
                    </div>
                  </section>
                ) : null}
                {qnaResponses.length === 0 ? <div className="empty-state"><h3>No questions yet</h3><p>After the first question, the UI will show the displayed answer, the deterministic answer, the formal basis used, and the linked evidence.</p></div> : (
                  <div className="page-grid">
                    {qnaResponses.map((response, index) => (
                      <article key={`${response.question}-${index}`} className="answer-card">
                        <div className="answer-card-header">
                          <h4>{response.question}</h4>
                          <div className="pill-row">
                            <span className={`pill ${response.llm_applied ? "pill-ok" : "pill-neutral"}`}>{response.llm_applied ? "LLM applied" : "Deterministic only"}</span>
                            <span className="pill pill-neutral">{response.model ?? "model not applicable"}</span>
                          </div>
                        </div>
                        {response.notes.length > 0 ? (
                          <div className={`status-banner ${response.llm_applied ? "is-neutral" : "is-warning"}`}>
                            {response.notes[0]}
                          </div>
                        ) : null}
                        <article className="artifact-block">
                          <div className="artifact-header"><h4>Displayed answer</h4></div>
                          <p>{response.displayed_answer}</p>
                        </article>
                        <div className="page-grid two-col">
                          <article className="artifact-block">
                            <div className="artifact-header"><h4>View without LLM</h4></div>
                            <p>{response.deterministic_answer}</p>
                            <p className="muted-copy">{response.deterministic_evidence_explanation}</p>
                          </article>
                          <article className="artifact-block">
                            <div className="artifact-header"><h4>Formal basis</h4></div>
                            <p>{response.formal_answer_basis ?? "No extra formal support was needed."}</p>
                            <p className="muted-copy">{response.formal_evidence_explanation ?? "No extra formal links were used."}</p>
                            <div className="pill-row">
                              {response.formal_artifacts_used.map((item) => <span key={item} className="pill pill-neutral">{item}</span>)}
                            </div>
                          </article>
                        </div>
                        {response.llm_evidence_explanation ? (
                          <article className="artifact-block">
                            <div className="artifact-header"><h4>LLM evidence explanation</h4></div>
                            <p>{response.llm_evidence_explanation}</p>
                          </article>
                        ) : null}
                        <article className="artifact-block">
                          <div className="artifact-header"><h4>Suggested next questions</h4></div>
                          <ul className="simple-list">
                            {response.suggested_next_questions.map((item) => <li key={item}>{item}</li>)}
                          </ul>
                        </article>
                      </article>
                    ))}
                  </div>
                )}
              </section>
            ) : null}
          </div>
        </div>
      </main>

      {showOntologyModal && baseOntologyDocument ? (
        <div className="modal-backdrop" onClick={() => setShowOntologyModal(false)}>
          <div className="modal-card" onClick={(event) => event.stopPropagation()}>
            <div className="artifact-header">
              <h4>{baseOntologyDocument.record.name}</h4>
              <button type="button" className="button-ghost" onClick={() => setShowOntologyModal(false)}>Close</button>
            </div>
            <p className="muted-copy">{baseOntologyDocument.record.description}</p>
            <pre className="code-block modal-code">{baseOntologyDocument.content}</pre>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function EmptyStepCard(props: { title: string; description: string }) {
  return (
    <section className="card">
      <div className="empty-state">
        <h3>{props.title}</h3>
        <p>{props.description}</p>
      </div>
    </section>
  );
}

function ComparativeAnswerCard(props: { response: ComparativeAnswerResponse; title: string }) {
  const { response, title } = props;
  return (
    <article className="card">
      <div className="card-header">
        <h3 className="card-title">{title}</h3>
        <p className="card-subtitle">{response.question}</p>
      </div>
      <div className="page-grid two-col">
        <article className="artifact-block">
          <div className="artifact-header"><h4>Response A: retrieval + LLM only</h4></div>
          <p>{response.retrieval_only.answer}</p>
          <p className="muted-copy">{response.retrieval_only.evidence_explanation}</p>
          <div className="pill-row">
            <span className="pill pill-neutral">{response.retrieval_only.evidence_count} retrieved excerpt(s)</span>
            <span className="pill pill-neutral">{response.retrieval_only.model ?? "model not available"}</span>
          </div>
        </article>
        <article className="artifact-block">
          <div className="artifact-header"><h4>Response B: full framework</h4></div>
          <p>{response.framework.answer}</p>
          <p className="muted-copy">{response.framework.evidence_explanation}</p>
          {response.framework.formal_answer_basis ? <p className="muted-copy">{response.framework.formal_answer_basis}</p> : null}
          <div className="pill-row">
            <span className={`pill ${response.framework.llm_applied ? "pill-ok" : "pill-neutral"}`}>{response.framework.llm_applied ? "LLM-enhanced final answer" : "Deterministic final answer"}</span>
            {response.framework.formal_artifacts_used.map((item) => <span key={item} className="pill pill-neutral">{item}</span>)}
          </div>
        </article>
      </div>
      <article className="artifact-block">
        <div className="artifact-header"><h4>Why this comparison matters</h4></div>
        <p>{response.insight}</p>
        <ul className="simple-list">
          {response.comparison_focus.map((item) => <li key={item}>{item}</li>)}
        </ul>
      </article>
    </article>
  );
}

function ArtifactDisclosure(props: { label: string; content: string }) {
  return (
    <details className="artifact-disclosure">
      <summary>{props.label}</summary>
      <pre className="code-block artifact-disclosure-code">{props.content}</pre>
    </details>
  );
}

function ClausePreviewCard(props: { clause: ClauseArtifact }) {
  const { clause } = props;
  return (
    <details className="clause-preview-card">
      <summary className="clause-preview-summary">
        <div className="clause-preview-heading">
          <strong>{clause.title}</strong>
          <span>{clause.clause_id}</span>
        </div>
        <p>{clause.evidence_excerpt || truncate(clause.text, 220)}</p>
      </summary>
      <div className="clause-preview-body">
        <pre className="code-inline clause-preview-text">{clause.text}</pre>
      </div>
    </details>
  );
}

function AmbiguityDisclosureCard(props: {
  issue: OnboardingContractDetailResponse["ambiguity_issues"][number];
  resolution?: OnboardingContractDetailResponse["disambiguation_events"][number];
}) {
  const { issue, resolution } = props;
  const selectedOption = resolution?.selected_option ?? "No recorded choice yet";
  const rejectedOption = resolution?.rejected_option ?? "No recorded alternative";
  const decisionFactors = resolution?.decision_factors ?? [];
  const likelySections = resolution?.likely_sections ?? [];

  return (
    <details className="ambiguity-card">
      <summary className="ambiguity-summary">
        <div className="ambiguity-summary-top">
          <strong>{issue.question}</strong>
          <span>{describeResolutionMode(issue.resolution_mode)}</span>
        </div>
        <p className="ambiguity-summary-choice">
          <strong>Current choice:</strong> {selectedOption}
        </p>
      </summary>

      <div className="ambiguity-body">
        {issue.context_excerpt ? (
          <article className="ambiguity-block">
            <h4>Excerpt that triggered the ambiguity</h4>
            <p className="ambiguity-context">{issue.context_excerpt}</p>
          </article>
        ) : null}

        {resolution ? (
          <>
            <div className="ambiguity-columns">
              <article className="ambiguity-block">
                <h4>Selected option</h4>
                <p>{selectedOption}</p>
              </article>
              <article className="ambiguity-block">
                <h4>Rejected alternative</h4>
                <p>{rejectedOption}</p>
              </article>
            </div>

            {resolution.comparison_summary ? (
              <article className="ambiguity-block">
                <h4>Why this one won</h4>
                <p>{resolution.comparison_summary}</p>
              </article>
            ) : null}

            <article className="ambiguity-block">
              <h4>How it was resolved</h4>
              <p>{resolution.rationale}</p>
            </article>

            {decisionFactors.length > 0 ? (
              <article className="ambiguity-block">
                <h4>Factors considered</h4>
                <ul className="simple-list">
                  {decisionFactors.map((factor) => <li key={factor}>{factor}</li>)}
                </ul>
              </article>
            ) : null}

            {likelySections.length > 0 ? (
              <article className="ambiguity-block">
                <h4>Most likely sections</h4>
                <div className="pill-row">
                  {likelySections.map((section) => <span key={section} className="pill pill-neutral">{section}</span>)}
                </div>
              </article>
            ) : null}
          </>
        ) : (
          <article className="ambiguity-block">
            <h4>Status</h4>
            <p>No resolution has been recorded for this ambiguity yet.</p>
          </article>
        )}
      </div>
    </details>
  );
}

function describeAlignmentIssueType(issueType: string) {
  const normalized = issueType.trim().toLowerCase();
  if (normalized === "metadata_key_outside_bootstrap") return "Metadata still outside the bootstrap scope";
  if (normalized === "clause_theme_outside_bootstrap") return "Clause theme still outside the bootstrap scope";
  if (normalized === "clause_fact_outside_bootstrap") return "Clause fact still outside the bootstrap scope";
  return issueType;
}

function GovernedAlignmentCard(props: {
  issue: OnboardingContractDetailResponse["alignment_issues"][number];
}) {
  const { issue } = props;
  const bootstrapStatus = issue.bootstrap_status === "expansion_candidate"
    ? "Kept and marked as a bootstrap expansion candidate"
    : issue.bootstrap_status === "accepted"
      ? "Accepted by the bootstrap"
      : "Needs review";

  return (
    <article className="alignment-card">
      <div className="alignment-card-top">
        <div>
          <strong>{issue.title || issue.clause_id || issue.field}</strong>
          <p className="muted-copy">{describeAlignmentIssueType(issue.issue_type)}</p>
        </div>
        <span className="pill pill-neutral">{bootstrapStatus}</span>
      </div>

      {issue.message ? (
        <article className="alignment-block">
          <h4>What was found</h4>
          <p>{issue.message}</p>
        </article>
      ) : null}

      {issue.why_it_happened ? (
        <article className="alignment-block">
          <h4>Why this appeared</h4>
          <p>{issue.why_it_happened}</p>
        </article>
      ) : null}

      {issue.action_taken ? (
        <article className="alignment-block">
          <h4>What the system did</h4>
          <p>{issue.action_taken}</p>
        </article>
      ) : null}

      <div className="alignment-meta">
        {issue.clause_id ? <span className="pill pill-neutral">Clause: {issue.clause_id}</span> : null}
        <span className="pill pill-neutral">Severity: {issue.severity}</span>
        <span className="pill pill-neutral">Field: {issue.field}</span>
      </div>
    </article>
  );
}

function ModernOnboardingStepView(props: {
  title: string;
  subtitle: string;
  job: OnboardingJobResponse | null;
  detail: OnboardingContractDetailResponse | null;
  selectedContractId: string | null;
  onSelectContract: (contractId: string) => void;
  expandedKeys: Record<string, boolean>;
  onToggleExpanded: (key: string) => void;
  detailError: string | null;
  highlightGoverned?: boolean;
}) {
  const { title, subtitle, job, detail, selectedContractId, onSelectContract, detailError, highlightGoverned } = props;
  const [visibleClauseCount, setVisibleClauseCount] = useState(10);

  useEffect(() => {
    setVisibleClauseCount(10);
  }, [job?.job_id, selectedContractId, detail?.contract.contract_id]);

  if (!job) return <EmptyStepCard title={`${title} has not run yet`} description="Click Start to generate this artifact." />;

  const totalClauses = detail?.contract.clauses.length ?? 0;
  const visibleClauses = detail?.contract.clauses.slice(0, visibleClauseCount) ?? [];
  const hasAmbiguities = Boolean(
    detail && (detail.ambiguity_issues.length > 0 || detail.disambiguation_events.length > 0),
  );

  return (
    <div className="page-grid">
      <section className="card">
        <div className="card-header">
          <h3 className="card-title">{title}</h3>
          <p className="card-subtitle">{subtitle}</p>
        </div>
        <div className="stats-grid">
          <div className="stat-card"><span className="summary-label">Files</span><strong>{job.file_count}</strong><p>{job.contracts.length} contract(s)</p></div>
          <div className="stat-card"><span className="summary-label">Clauses</span><strong>{job.contracts.reduce((total, item) => total + item.clause_count, 0)}</strong><p>{highlightGoverned ? "under bootstrap governance" : "extracted from the raw text"}</p></div>
          <div className="stat-card"><span className="summary-label">Ambiguities</span><strong>{job.ambiguity_issues.length}</strong><p>{formatResolutionCount(job.disambiguation_events.length)}</p></div>
        </div>
      </section>

      <section className="card">
        <div className="card-header">
          <h3 className="card-title">Processed contracts</h3>
          <p className="card-subtitle">Choose a contract to review the Prolog and the initial clause reading.</p>
        </div>
        <div className="contract-selector-grid">
          {job.contracts.map((contract) => (
            <button key={contract.contract_id} type="button" className={`contract-selector ${selectedContractId === contract.contract_id ? "is-selected" : ""}`} onClick={() => onSelectContract(contract.contract_id)}>
              <strong>{contract.contract_id}</strong>
              <span>{contract.clause_count} clauses</span>
            </button>
          ))}
        </div>
      </section>

      {detailError ? <div className="status-banner is-danger">{detailError}</div> : null}

      {detail ? (
        <>
          {detail.trust_report.warnings.length > 0 ? (
            <section className="card">
              <div className="artifact-header"><h4>Warnings</h4></div>
              <div className="warning-stack">
                {detail.trust_report.warnings.map((warning) => (
                  <article key={warning} className="warning-card">
                    <p>{warning}</p>
                  </article>
                ))}
              </div>
            </section>
          ) : null}

          {hasAmbiguities && !highlightGoverned ? (
            <section className="card">
              <div className="card-header">
                <h3 className="card-title">Ambiguities and resolutions</h3>
                <p className="card-subtitle">Click each ambiguity to compare the selected option with the rejected alternative and understand why that decision was made.</p>
              </div>
              <div className="page-grid">
                {detail.ambiguity_issues.map((issue) => {
                  const resolution = detail.disambiguation_events.find((event) => event.question === issue.question);
                  return <AmbiguityDisclosureCard key={`${issue.contract_id}-${issue.question}`} issue={issue} resolution={resolution} />;
                })}
              </div>
            </section>
          ) : null}

          <section className="card">
            <div className="artifact-header"><h4>Generated Prolog</h4></div>
            <ArtifactDisclosure label="Open generated Prolog" content={detail.contract_prolog ?? "No Prolog available."} />
          </section>

          <section className="card">
            <div className="card-header">
              <h3 className="card-title">Generated clauses</h3>
              <p className="card-subtitle">The list starts with the first 10 clauses. Open a card to read the full text and load 10 more whenever you want.</p>
            </div>
            <div className="section-heading">
              <p className="subtle-note">{Math.min(visibleClauses.length, totalClauses)} of {totalClauses} clause(s) visible.</p>
              <div className="button-row">
                {visibleClauseCount < totalClauses ? (
                  <button type="button" className="button-ghost" onClick={() => setVisibleClauseCount((current) => current + 10)}>
                    Show 10 more
                  </button>
                ) : null}
                {visibleClauseCount > 10 ? (
                  <button type="button" className="button-ghost" onClick={() => setVisibleClauseCount(10)}>
                    Back to 10
                  </button>
                ) : null}
              </div>
            </div>
            <div className="clause-preview-grid">
              {visibleClauses.map((clause) => (
                <ClausePreviewCard key={clause.clause_id} clause={clause} />
              ))}
            </div>
          </section>

          {highlightGoverned ? (
            <section className="card">
              <div className="page-grid two-col">
                <article className="artifact-block">
                  <div className="artifact-header"><h4>Points the bootstrap had to evaluate</h4></div>
                  <p className="subtle-note">
                    This section shows only the points where the governed reading found something that was not frozen in the same way by the bootstrap.
                    That does not mean information was lost: the contract and its facts still remain in the governed Prolog.
                  </p>
                  {detail.alignment_issues.length === 0 ? <p>This contract was fully covered by the current bootstrap scope.</p> : (
                    <div className="page-grid">
                      {detail.alignment_issues.map((issue) => (
                        <GovernedAlignmentCard
                          key={`${issue.issue_type}-${issue.field}-${issue.clause_id ?? "global"}`}
                          issue={issue}
                        />
                      ))}
                    </div>
                  )}
                </article>
                <article className="artifact-block">
                  <div className="artifact-header"><h4>Reading decisions for this contract</h4></div>
                  <p className="subtle-note">
                    Here the system shows the ambiguities it detected, where they came from, which options were compared, and why one reading was chosen.
                  </p>
                  {!hasAmbiguities ? <p>No relevant ambiguities were found for this contract.</p> : (
                    <div className="page-grid">
                      {detail.ambiguity_issues.map((issue) => {
                        const resolution = detail.disambiguation_events.find((event) => event.question === issue.question);
                        return (
                          <AmbiguityDisclosureCard
                            key={`${issue.contract_id}-${issue.question}`}
                            issue={issue}
                            resolution={resolution}
                          />
                        );
                      })}
                    </div>
                  )}
                </article>
              </div>
            </section>
          ) : null}
        </>
      ) : null}
    </div>
  );
}

function OnboardingStepView(props: {
  title: string;
  subtitle: string;
  job: OnboardingJobResponse | null;
  detail: OnboardingContractDetailResponse | null;
  selectedContractId: string | null;
  onSelectContract: (contractId: string) => void;
  expandedKeys: Record<string, boolean>;
  onToggleExpanded: (key: string) => void;
  detailError: string | null;
  highlightGoverned?: boolean;
}) {
  const { title, subtitle, job, detail, selectedContractId, onSelectContract, expandedKeys, onToggleExpanded, detailError, highlightGoverned } = props;
  if (!job) return <EmptyStepCard title={`${title} has not run yet`} description="Click Start to generate this artifact." />;
  const clauseKey = `${job.job_id}:clauses`;
  const visibleClauses = detail?.contract.clauses ? (expandedKeys[clauseKey] ? detail.contract.clauses : detail.contract.clauses.slice(0, 10)) : [];
  return (
    <div className="page-grid">
      <section className="card">
        <div className="card-header">
          <h3 className="card-title">{title}</h3>
          <p className="card-subtitle">{subtitle}</p>
        </div>
        <div className="stats-grid">
          <div className="stat-card"><span className="summary-label">Job</span><strong>{job.job_id}</strong><p>{formatDate(job.completed_at)}</p></div>
          <div className="stat-card"><span className="summary-label">Files</span><strong>{job.file_count}</strong><p>{job.contracts.length} contract(s)</p></div>
          <div className="stat-card"><span className="summary-label">Clauses</span><strong>{job.contracts.reduce((total, item) => total + item.clause_count, 0)}</strong><p>{highlightGoverned ? "under bootstrap governance" : "extracted from the raw text"}</p></div>
          <div className="stat-card"><span className="summary-label">Ambiguities</span><strong>{job.ambiguity_issues.length}</strong><p>{formatResolutionCount(job.disambiguation_events.length)}</p></div>
        </div>
      </section>

      <section className="card">
        <div className="card-header">
          <h3 className="card-title">Processed contracts</h3>
          <p className="card-subtitle">Click a contract to inspect clauses, source links, the trust report, and the Prolog.</p>
        </div>
        <div className="contract-selector-grid">
          {job.contracts.map((contract) => (
            <button key={contract.contract_id} type="button" className={`contract-selector ${selectedContractId === contract.contract_id ? "is-selected" : ""}`} onClick={() => onSelectContract(contract.contract_id)}>
              <strong>{contract.contract_id}</strong>
              <span>{contract.clause_count} clauses</span>
            </button>
          ))}
        </div>
      </section>

      {detailError ? <div className="status-banner is-danger">{detailError}</div> : null}

      {detail ? (
        <>
          <section className="card">
            <div className="page-grid two-col">
              <article className="artifact-block">
                <div className="artifact-header"><h4>Metadata</h4></div>
                <ArtifactDisclosure label="View full metadata" content={prettyJson(detail.contract.metadata)} />
              </article>
              <article className="artifact-block">
                <div className="artifact-header"><h4>Trust report</h4></div>
                <p>{detail.trust_report.provenance_summary}</p>
                <div className="pill-row">
                  {detail.trust_report.generated_steps.map((item) => <span key={item} className="pill pill-neutral">{item}</span>)}
                  {detail.trust_report.warnings.map((warning) => <span key={warning} className="pill pill-warning">{warning}</span>)}
                </div>
              </article>
            </div>
          </section>

          <section className="card">
            <div className="card-header">
              <h3 className="card-title">Generated clauses</h3>
              <p className="card-subtitle">You can read the first 10 or expand everything to see exactly what the framework generated.</p>
            </div>
            <div className="button-row">
              <button type="button" className="button-ghost" onClick={() => onToggleExpanded(clauseKey)}>
                {expandedKeys[clauseKey] ? "Show less" : "View all clauses"}
              </button>
            </div>
            <div className="page-grid">
              {visibleClauses.map((clause) => (
                <article key={clause.clause_id} className="list-card">
                  <div className="list-card-header"><strong>{clause.title}</strong><span>{clause.clause_id}</span></div>
                  <p>{clause.evidence_excerpt || truncate(clause.text, 260)}</p>
                </article>
              ))}
            </div>
          </section>

          <section className="card">
            <div className="page-grid two-col">
              <article className="artifact-block">
                <div className="artifact-header"><h4>Source links</h4></div>
                <ul className="simple-list">
                  {detail.source_links.links.slice(0, 12).map((link) => (
                    <li key={link.clause_id}><strong>{link.clause_id}:</strong> {truncate(link.evidence_excerpt, 140)}</li>
                  ))}
                </ul>
              </article>
              <article className="artifact-block">
                <div className="artifact-header"><h4>Contract Prolog</h4></div>
                <ArtifactDisclosure label="View contract Prolog" content={detail.contract_prolog ?? "No Prolog available."} />
              </article>
            </div>
          </section>

          {highlightGoverned ? (
            <section className="card">
              <div className="page-grid two-col">
                <article className="artifact-block">
                  <div className="artifact-header"><h4>Alignment issues</h4></div>
                  {detail.alignment_issues.length === 0 ? <p>No alignment issues for this contract.</p> : (
                    <ul className="simple-list">
                      {detail.alignment_issues.map((issue) => (
                        <li key={`${issue.issue_type}-${issue.field}-${issue.clause_id ?? "global"}`}>
                          <strong>{issue.field}</strong> - {issue.issue_type} - {issue.severity}{issue.message ? ` - ${issue.message}` : ""}
                        </li>
                      ))}
                    </ul>
                  )}
                </article>
                <article className="artifact-block">
                  <div className="artifact-header"><h4>LLM disambiguation</h4></div>
                  {detail.ambiguity_issues.length === 0 ? <p>No relevant ambiguities for this contract.</p> : (
                    <div className="page-grid">
                      {detail.ambiguity_issues.map((issue) => {
                        const resolution = detail.disambiguation_events.find((event) => event.question === issue.question);
                        return (
                          <article key={issue.question} className="list-card">
                            <div className="list-card-header"><strong>{issue.question}</strong><span>{issue.resolution_mode}</span></div>
                            <p>{issue.context_excerpt ?? "No extra context."}</p>
                            {resolution ? <p className="muted-copy"><strong>Decision:</strong> {resolution.selected_option ?? "No explicit option"} - {resolution.rationale}</p> : null}
                          </article>
                        );
                      })}
                    </div>
                  )}
                </article>
              </div>
            </section>
          ) : null}
        </>
      ) : null}
    </div>
  );
}

function OntologyBootstrapStepView(props: {
  job: GenerateOntologyBootstrapJobResponse | null;
}) {
  const { job } = props;
  if (!job) return <EmptyStepCard title="Ontology bootstrap has not been generated yet" description="It is calculated automatically after structural onboarding." />;
  return (
    <div className="page-grid">
      <section className="card">
        <div className="card-header">
          <h3 className="card-title">Ontology bootstrap</h3>
          <p className="card-subtitle">In v0 this step lived in the ontology bootstrap notebook. Here it is an explicit framework stage using the fixed v1 ontology and automatically selected gold contracts.</p>
        </div>
        <div className="stats-grid">
          <div className="stat-card"><span className="summary-label">Base ontology</span><strong>{job.base_ontology_name}</strong><p>{job.base_ontology_id}</p></div>
          <div className="stat-card"><span className="summary-label">Gold contracts</span><strong>{job.selected_gold_contract_ids.length}</strong><p>{job.selected_gold_contract_ids.join(", ")}</p></div>
          <div className="stat-card"><span className="summary-label">Allowed metadata keys</span><strong>{job.summary.allowed_metadata_keys.length}</strong><p>frozen vocabulary</p></div>
          <div className="stat-card"><span className="summary-label">Allowed fact types</span><strong>{job.summary.allowed_fact_types.length}</strong><p>case-specific TBox</p></div>
          <div className="stat-card"><span className="summary-label">Canonical entities</span><strong>{job.summary.canonical_entity_labels.length}</strong><p>merged gold model</p></div>
          <div className="stat-card"><span className="summary-label">Canonical conditions</span><strong>{job.summary.canonical_condition_predicates.length}</strong><p>case baseline</p></div>
        </div>
      </section>

      <section className="card">
        <div className="card-header"><h3 className="card-title">Automatic gold-contract selection</h3></div>
        <div className="page-grid">
          {job.candidates.map((candidate) => (
            <article key={candidate.contract_id} className="list-card">
              <div className="list-card-header"><strong>{candidate.contract_id}</strong><span>score {candidate.score}</span></div>
              <ul className="simple-list">
                {candidate.reasons.map((reason) => <li key={reason}>{reason}</li>)}
              </ul>
            </article>
          ))}
        </div>
      </section>

      <section className="card">
        <div className="page-grid two-col">
          <article className="artifact-block">
            <div className="artifact-header"><h4>Canonical merged-gold semantic model</h4></div>
            <p><strong>Entity labels:</strong> {job.summary.canonical_entity_labels.join(", ") || "None"}</p>
            <p><strong>Relation types:</strong> {job.summary.canonical_relation_types.join(", ") || "None"}</p>
            <p><strong>Condition predicates:</strong> {job.summary.canonical_condition_predicates.join(", ") || "None"}</p>
            <ArtifactDisclosure
              label="View canonical merged-gold payload"
              content={prettyJson((job.ontology_bootstrap_payload as { canonical_merged_gold_model?: unknown }).canonical_merged_gold_model ?? {})}
            />
          </article>
          <article className="artifact-block">
            <div className="artifact-header"><h4>Bootstrap Prolog</h4></div>
            <ArtifactDisclosure label="View bootstrap Prolog" content={job.ontology_bootstrap_prolog_content} />
          </article>
        </div>
      </section>
    </div>
  );
}

function UfoProjectionStepView(props: {
  job: GenerateUfoProjectionJobResponse | null;
  expandedKeys: Record<string, boolean>;
  onToggleExpanded: (key: string) => void;
}) {
  const { job, expandedKeys, onToggleExpanded } = props;
  if (!job) return <EmptyStepCard title="UFO projection has not been generated yet" description="It appears automatically right after governed onboarding." />;
  const entityKey = `${job.job_id}:entities`;
  const relationKey = `${job.job_id}:relations`;
  const visibleEntities = expandedKeys[entityKey] ? job.entities : job.entities.slice(0, 20);
  const visibleRelations = expandedKeys[relationKey] ? job.relations : job.relations.slice(0, 24);
  return (
    <div className="page-grid">
      <section className="card">
        <div className="card-header">
          <h3 className="card-title">UFO projection</h3>
          <p className="card-subtitle">This stage corresponds to the UFO track in v0, but now as an explicit and continuous part of the framework.</p>
        </div>
        <div className="stats-grid">
          <div className="stat-card"><span className="summary-label">Job</span><strong>{job.job_id}</strong><p>{formatDate(job.completed_at)}</p></div>
          <div className="stat-card"><span className="summary-label">Entities</span><strong>{job.entity_count}</strong><p>relators and legal moments</p></div>
          <div className="stat-card"><span className="summary-label">Relations</span><strong>{job.relations.length}</strong><p>role, duty, right and participation links</p></div>
          <div className="stat-card"><span className="summary-label">Base ontology</span><strong>{job.base_ontology_id}</strong><p>local fixed ontology in v1</p></div>
        </div>
      </section>
      {job.policy_snapshot ? (
        <section className="card">
          <div className="card-header">
            <h3 className="card-title">Active domain policy</h3>
            <p className="card-subtitle">This policy snapshot combines framework defaults with human semantic commitments already accepted in the current session.</p>
          </div>
          <div className="stats-grid">
            <div className="stat-card"><span className="summary-label">Profile</span><strong>{job.policy_snapshot.profile_id}</strong></div>
            <div className="stat-card"><span className="summary-label">Commitments applied</span><strong>{job.policy_snapshot.commitments_applied}</strong></div>
            <div className="stat-card"><span className="summary-label">Policy items</span><strong>{job.policy_snapshot.items.length}</strong></div>
          </div>
          <div className="page-grid">
            {job.policy_snapshot.items.map((item) => (
              <article key={item.policy_key} className="list-card compact">
                <div className="list-card-header"><strong>{item.label}</strong><span>{item.source}</span></div>
                <p>{item.description}</p>
                <p><strong>Selected option:</strong> {item.selected_option}</p>
                <p className="muted-copy"><strong>Formal rule:</strong> {item.formal_rule}</p>
              </article>
            ))}
          </div>
        </section>
      ) : null}
      <section className="card">
        <div className="button-row">
          <button type="button" className="button-ghost" onClick={() => onToggleExpanded(entityKey)}>
            {expandedKeys[entityKey] ? "Show less" : "View more entities"}
          </button>
          <button type="button" className="button-ghost" onClick={() => onToggleExpanded(relationKey)}>
            {expandedKeys[relationKey] ? "Show fewer relations" : "View more relations"}
          </button>
        </div>
        <div className="page-grid two-col">
          <article className="artifact-block">
            <div className="artifact-header"><h4>Populated UFO entities</h4></div>
            <div className="page-grid">
              {visibleEntities.map((entity) => (
                <article key={entity.entity_id} className="list-card">
                  <div className="list-card-header"><strong>{entity.entity_id}</strong><span>{entity.entity_type}</span></div>
                  <pre className="code-inline">{prettyJson(entity.attributes)}</pre>
                </article>
              ))}
            </div>
          </article>
          <article className="artifact-block">
            <div className="artifact-header"><h4>UFO relations</h4></div>
            <div className="page-grid">
              {visibleRelations.map((relation) => (
                <article key={relation.relation_id} className="list-card compact">
                  <div className="list-card-header"><strong>{relation.relation_type}</strong><span>{relation.source_contract_id}</span></div>
                  <p>{relation.source_entity_id} {'->'} {relation.target_entity_id}</p>
                  {relation.rationale ? <p className="muted-copy">{relation.rationale}</p> : null}
                </article>
              ))}
            </div>
          </article>
        </div>
      </section>
      <section className="card">
        <div className="page-grid two-col">
          <article className="artifact-block"><div className="artifact-header"><h4>Mapping report</h4></div><ArtifactDisclosure label="View report" content={prettyJson(job.mapping_report)} /></article>
          <article className="artifact-block"><div className="artifact-header"><h4>UFO Prolog</h4></div><ArtifactDisclosure label="View UFO Prolog" content={job.ufo_projection_prolog_content} /></article>
        </div>
      </section>
    </div>
  );
}

function RequirementsStepView(props: { job: SemanticRequirementsJobResponse | null }) {
  const { job } = props;
  if (!job) return <EmptyStepCard title="Requirements have not been generated yet" description="They appear automatically after the UFO projection." />;
  return (
    <div className="page-grid">
      <section className="card">
        <div className="card-header">
          <h3 className="card-title">Semantic requirements</h3>
          <p className="card-subtitle">This stage corresponds to semantic unpacking in v0: it transforms the user need into reusable concepts and question frames.</p>
        </div>
        <div className="stats-grid">
          <div className="stat-card"><span className="summary-label">Concepts</span><strong>{job.concept_count}</strong></div>
          <div className="stat-card"><span className="summary-label">Entities</span><strong>{job.entities.length}</strong></div>
          <div className="stat-card"><span className="summary-label">Conditions</span><strong>{job.conditions.length}</strong></div>
          <div className="stat-card"><span className="summary-label">Question frames</span><strong>{job.question_count}</strong></div>
          <div className="stat-card"><span className="summary-label">Ambiguities</span><strong>{job.ambiguities.length}</strong></div>
        </div>
      </section>
      <section className="card">
        <div className="page-grid two-col">
          <article className="artifact-block">
            <div className="artifact-header"><h4>Concepts</h4></div>
            <ul className="simple-list">
              {job.concepts.map((concept) => <li key={concept.concept_id}><strong>{concept.label}</strong> - {concept.description}</li>)}
            </ul>
          </article>
          <article className="artifact-block">
            <div className="artifact-header"><h4>Question frames</h4></div>
            <ul className="simple-list">
              {job.question_frames.map((question) => (
                <li key={question.question_id}>
                  <strong>{question.question}</strong> - {question.intent}
                  <br />
                  <span className="muted-copy">
                    Targets: {question.target_entity_ids.join(", ") || "None"} | Conditions: {question.target_condition_ids.join(", ") || "None"}
                  </span>
                </li>
              ))}
            </ul>
          </article>
        </div>
      </section>
      <section className="card">
        <div className="page-grid two-col">
          <article className="artifact-block">
            <div className="artifact-header"><h4>Unpacked entities and relations</h4></div>
            <div className="page-grid">
              {job.entities.map((entity) => (
                <article key={entity.entity_id} className="list-card compact">
                  <div className="list-card-header"><strong>{entity.label}</strong><span>{entity.entity_type}</span></div>
                  <p><strong>Qualifiers:</strong> {entity.qualifiers.join(", ") || "None"}</p>
                  <p><strong>Mentions:</strong> {entity.mentions.join(", ") || "None"}</p>
                </article>
              ))}
              {job.relations.map((relation) => (
                <article key={relation.relation_id} className="list-card compact">
                  <div className="list-card-header"><strong>{relation.relation_type}</strong><span>{relation.relation_id}</span></div>
                  <p>{relation.source_entity_id} {'->'} {relation.target_entity_id}</p>
                  {relation.rationale ? <p className="muted-copy">{relation.rationale}</p> : null}
                </article>
              ))}
            </div>
          </article>
          <article className="artifact-block">
            <div className="artifact-header"><h4>Evaluable conditions and ambiguities</h4></div>
            <div className="page-grid">
              {job.conditions.map((condition) => (
                <article key={condition.condition_id} className="list-card compact">
                  <div className="list-card-header"><strong>{condition.label}</strong><span>{condition.expected_value}</span></div>
                  <p><strong>Predicate:</strong> {condition.predicate}</p>
                  <p>{condition.truth_requirement}</p>
                  <p className="muted-copy">{condition.evidence_requirement}</p>
                </article>
              ))}
              {job.ambiguities.map((ambiguity) => (
                <article key={ambiguity.ambiguity_id} className="list-card compact">
                  <div className="list-card-header"><strong>{ambiguity.question}</strong><span>{ambiguity.category}</span></div>
                  <p>{ambiguity.why_ambiguous}</p>
                  <p><strong>Recommended:</strong> {ambiguity.recommended_option ?? "None"}</p>
                </article>
              ))}
            </div>
          </article>
        </div>
      </section>
    </div>
  );
}

function SemanticBridgeStepView(props: { job: SemanticBridgeJobResponse | null }) {
  const { job } = props;
  if (!job) return <EmptyStepCard title="Semantic bridge has not been generated yet" description="It appears as soon as the requirements step finishes." />;
  return (
    <div className="page-grid">
      <section className="card">
        <div className="card-header">
          <h3 className="card-title">Semantic bridge</h3>
          <p className="card-subtitle">The bridge transforms requirements into interpretable criteria, aliases, and signatures that support the KB, grounding, questions, and answers.</p>
        </div>
        <div className="stats-grid">
          <div className="stat-card"><span className="summary-label">Criteria</span><strong>{job.criterion_count}</strong></div>
          <div className="stat-card"><span className="summary-label">Signatures</span><strong>{job.signature_count}</strong></div>
          <div className="stat-card"><span className="summary-label">Mappings</span><strong>{job.mappings.length}</strong></div>
          <div className="stat-card"><span className="summary-label">Bridge conditions</span><strong>{job.conditions.length}</strong></div>
        </div>
      </section>
      <section className="card">
        <div className="page-grid two-col">
          <article className="artifact-block">
            <div className="artifact-header"><h4>Criteria</h4></div>
            <div className="page-grid">
              {job.criteria.map((criterion) => (
                <article key={criterion.criterion_id} className="list-card">
                  <div className="list-card-header"><strong>{criterion.label}</strong><span>{criterion.criterion_id}</span></div>
                  <p>{criterion.intent}</p>
                  <div className="pill-row">
                    {criterion.target_concepts.map((concept) => <span key={concept} className="pill pill-neutral">{concept}</span>)}
                  </div>
                  <p className="muted-copy"><strong>Entities:</strong> {criterion.target_entity_ids.join(", ") || "None"}</p>
                  <p className="muted-copy"><strong>Conditions:</strong> {criterion.required_condition_ids.join(", ") || "None"}</p>
                </article>
              ))}
            </div>
          </article>
          <article className="artifact-block">
            <div className="artifact-header"><h4>Signatures</h4></div>
            <div className="page-grid">
              {job.signatures.map((signature) => (
                <article key={signature.criterion_id} className="list-card">
                  <div className="list-card-header"><strong>{signature.criterion_id}</strong></div>
                  <p><strong>Topic tags:</strong> {signature.topic_tags.join(", ")}</p>
                  <p><strong>Action tags:</strong> {signature.action_tags.join(", ")}</p>
                  <p><strong>Aliases:</strong> {signature.aliases.join(", ")}</p>
                  <p><strong>Normalized concepts:</strong> {signature.normalized_concepts.join(", ") || "None"}</p>
                </article>
              ))}
            </div>
          </article>
        </div>
      </section>
      <section className="card">
        <div className="page-grid two-col">
          <article className="artifact-block">
            <div className="artifact-header"><h4>Intent-to-semantic mappings</h4></div>
            <div className="page-grid">
              {job.mappings.map((mapping) => (
                <article key={mapping.mapping_id} className="list-card compact">
                  <div className="list-card-header"><strong>{mapping.question_id}</strong><span>{mapping.mapping_id}</span></div>
                  <p>{mapping.source_fragment}</p>
                  <p><strong>Entities:</strong> {mapping.mapped_entity_ids.join(", ") || "None"}</p>
                  <p><strong>Relations:</strong> {mapping.mapped_relation_ids.join(", ") || "None"}</p>
                  <p><strong>Conditions:</strong> {mapping.mapped_condition_ids.join(", ") || "None"}</p>
                  <p className="muted-copy">{mapping.rationale}</p>
                  {mapping.unresolved_gaps.length ? <p className="muted-copy"><strong>Open gaps:</strong> {mapping.unresolved_gaps.join("; ")}</p> : null}
                </article>
              ))}
            </div>
          </article>
          <article className="artifact-block">
            <div className="artifact-header"><h4>Evaluable bridge conditions</h4></div>
            <div className="page-grid">
              {job.conditions.map((condition) => (
                <article key={condition.condition_id} className="list-card compact">
                  <div className="list-card-header"><strong>{condition.label}</strong><span>{condition.criterion_id}</span></div>
                  <p><strong>Predicate:</strong> {condition.predicate}</p>
                  <p><strong>Expected:</strong> {condition.expected_value}</p>
                  <p>{condition.evaluation_rule}</p>
                  <p className="muted-copy"><strong>Evidence terms:</strong> {condition.evidence_terms.join(", ") || "None"}</p>
                </article>
              ))}
            </div>
          </article>
        </div>
      </section>
    </div>
  );
}

function KnowledgeBaseStepView(props: {
  job: GenerateKnowledgeBaseJobResponse | null;
  governedDetail: OnboardingContractDetailResponse | null;
  expandedKeys: Record<string, boolean>;
  onToggleExpanded: (key: string) => void;
}) {
  const { job, governedDetail, expandedKeys, onToggleExpanded } = props;
  if (!job) return <EmptyStepCard title="Knowledge base has not been generated yet" description="It consolidates governed contracts with the semantic bridge criteria." />;
  const criteriaKey = `${job.job_id}:criteria`;
  const evidenceKey = `${job.job_id}:evidences`;
  const visibleCriteria = expandedKeys[criteriaKey] ? job.criteria : job.criteria.slice(0, 12);
  const visibleEvidences = expandedKeys[evidenceKey] ? job.evidences : job.evidences.slice(0, 12);
  const criteriaPreview = visibleCriteria.length;
  const evidencePreview = visibleEvidences.length;
  return (
    <div className="page-grid">
      <section className="card">
        <div className="card-header">
          <h3 className="card-title">Knowledge base</h3>
          <p className="card-subtitle">The KB makes the framework hotspot explicit: it brings together reusable contracts, criteria, and evidence, something that was spread across notebooks and Prolog files in v0.</p>
        </div>
        <div className="stats-grid">
          <div className="stat-card"><span className="summary-label">Knowledge base ID</span><strong>{job.knowledge_base_id}</strong></div>
          <div className="stat-card"><span className="summary-label">Contracts</span><strong>{job.contract_count}</strong></div>
          <div className="stat-card"><span className="summary-label">Criteria</span><strong>{job.criterion_count}</strong></div>
          <div className="stat-card"><span className="summary-label">Evidence</span><strong>{job.evidence_count}</strong></div>
        </div>
      </section>

      <section className="card">
        <div className="artifact-header"><h4>Knowledge base manifest</h4></div>
        <ArtifactDisclosure label="View full manifest" content={prettyJson(job.manifest)} />
      </section>

      <section className="card">
        <div className="card-header">
          <h3 className="card-title">Materialized contracts and criteria</h3>
          <p className="card-subtitle">The KB shows the persisted contracts and the criteria it consolidated to answer the competency questions.</p>
        </div>
        <div className="page-grid two-col">
          <article className="artifact-block">
            <div className="artifact-header"><h4>KB contracts</h4></div>
            <div className="page-grid">
              {job.contracts.map((contract) => (
                <article key={contract.contract_id} className="list-card">
                  <div className="list-card-header"><strong>{contract.contract_id}</strong><span>{contract.file_type}</span></div>
                  <p><strong>Clauses:</strong> {contract.clause_count}</p>
                  <p><strong>Linked criteria:</strong> {contract.matched_criteria.join(", ") || "None"}</p>
                </article>
              ))}
            </div>
          </article>
          <article className="artifact-block">
            <div className="artifact-header"><h4>KB criteria</h4></div>
            <div className="page-grid">
              {visibleCriteria.map((criterion) => (
                <article key={criterion.criterion_id} className="list-card">
                  <div className="list-card-header"><strong>{criterion.label}</strong><span>{criterion.criterion_id}</span></div>
                  <p><strong>Intent:</strong> {criterion.intent}</p>
                  <p><strong>Contracts:</strong> {criterion.contract_ids.join(", ") || "None"}</p>
                  <p><strong>Evidence:</strong> {criterion.evidence_count}</p>
                </article>
              ))}
            </div>
          </article>
        </div>
      </section>

      {governedDetail ? (
        <section className="card">
          <div className="card-header">
            <h3 className="card-title">Normalized clauses feeding the KB</h3>
            <p className="card-subtitle">The KB uses the exact clauses from governed onboarding. This preview makes that relationship explicit.</p>
          </div>
          <div className="page-grid">
            {governedDetail.contract.clauses.slice(0, 10).map((clause) => (
              <article key={clause.clause_id} className="list-card">
                <div className="list-card-header"><strong>{clause.title}</strong><span>{clause.clause_id}</span></div>
                <p>{clause.evidence_excerpt}</p>
              </article>
            ))}
          </div>
        </section>
      ) : null}

      <section className="card">
        <div className="button-row">
          <button type="button" className="button-ghost" onClick={() => onToggleExpanded(criteriaKey)}>
            {expandedKeys[criteriaKey] ? "Show fewer criteria" : "View more criteria"}
          </button>
          <button type="button" className="button-ghost" onClick={() => onToggleExpanded(evidenceKey)}>
            {expandedKeys[evidenceKey] ? "Show less evidence" : "View more evidence"}
          </button>
        </div>
        <div className="page-grid two-col">
          <article className="artifact-block"><div className="artifact-header"><h4>Criteria</h4></div><p>{criteriaPreview} criterion/criteria visible in this preview. The rest remains in the persisted KB artifact.</p></article>
          <article className="artifact-block"><div className="artifact-header"><h4>Evidence</h4></div><p>{evidencePreview} evidence item(s) visible in this preview. The answers layer reuses this set when answering the competency questions.</p></article>
        </div>
      </section>
    </div>
  );
}

function SemanticGroundStepView(props: {
  session: SessionCreateResponse | null;
  setSession: (value: SessionCreateResponse | ((current: SessionCreateResponse | null) => SessionCreateResponse | null)) => void;
  clarificationJob: ClarificationCycleJobResponse | null;
  setClarificationJob: (value: ClarificationCycleJobResponse | ((current: ClarificationCycleJobResponse | null) => ClarificationCycleJobResponse | null)) => void;
  job: GenerateSemanticGroundJobResponse | null;
  setJob: (value: GenerateSemanticGroundJobResponse | ((current: GenerateSemanticGroundJobResponse | null) => GenerateSemanticGroundJobResponse | null)) => void;
  competencyQuestionsJob: GenerateCompetencyQuestionsJobResponse | null;
  knowledgeBaseJob: GenerateKnowledgeBaseJobResponse | null;
  ontologyBootstrap: GenerateOntologyBootstrapJobResponse | null;
  ufoProjection: GenerateUfoProjectionJobResponse | null;
  setAnswersJob: (value: GenerateAnswersJobResponse | ((current: GenerateAnswersJobResponse | null) => GenerateAnswersJobResponse | null)) => void;
  setQnaResponses: (value: AskAnswersResponse[] | ((current: AskAnswersResponse[]) => AskAnswersResponse[])) => void;
  expandedKeys: Record<string, boolean>;
  onToggleExpanded: (key: string) => void;
}) {
  const { session, setSession, clarificationJob, setClarificationJob, job, setJob, competencyQuestionsJob, knowledgeBaseJob, ontologyBootstrap, ufoProjection, setAnswersJob, setQnaResponses, expandedKeys, onToggleExpanded } = props;
  if (!job) return <EmptyStepCard title="Semantic ground has not been generated yet" description="It appears after the consolidated knowledge base and closes the formal layer of the pipeline." />;
  const linksKey = `${job.job_id}:links`;
  const conditionsKey = `${job.job_id}:conditions`;
  const gapsKey = `${job.job_id}:gaps`;
  const visibleLinks = expandedKeys[linksKey] ? job.links : job.links.slice(0, 14);
  const visibleConditions = expandedKeys[conditionsKey] ? job.condition_assessments : job.condition_assessments.slice(0, 18);
  const visibleGaps = expandedKeys[gapsKey] ? job.gaps : job.gaps.slice(0, 12);

  async function handleClarificationAccept(prompt: ClarificationCycleJobResponse["prompts"][number]) {
    if (!session || !prompt.recommended_option) return;
    const updatedSession = await saveClarificationCommitment({
      session_id: session.session_id,
      category: prompt.category,
      question: prompt.question,
      selected_option: prompt.recommended_option,
      rationale: "Accepted from the clarification-cycle panel in the semantic-ground stage.",
      source_stage: prompt.source_stage,
      policy_key: prompt.policy_key,
      formal_rule: prompt.formal_rule,
      affected_stages: prompt.affected_stages,
      expected_after_state: prompt.expected_after_state,
    });
    setSession((current) => (current ? { ...current, clarification_commitments: updatedSession.clarification_commitments } : current));
    const rerunGround = await startSemanticGroundGeneration({
      session_id: updatedSession.session_id,
      semantic_requirements_job_id: job.semantic_requirements_job_id,
      semantic_bridge_job_id: job.semantic_bridge_job_id,
      knowledge_base_id: job.knowledge_base_id,
      ontology_bootstrap_job_id: job.ontology_bootstrap_job_id,
      ufo_projection_job_id: job.ufo_projection_job_id,
    });
    setJob(rerunGround);
    const rerunClarification = await startClarificationCycle({
      session_id: updatedSession.session_id,
      semantic_requirements_job_id: job.semantic_requirements_job_id,
      semantic_ground_job_id: rerunGround.job_id,
    });
    setClarificationJob(rerunClarification);
    if (knowledgeBaseJob && competencyQuestionsJob && ontologyBootstrap && ufoProjection) {
      const rerunAnswers = await startAnswersGeneration({
        knowledge_base_id: knowledgeBaseJob.knowledge_base_id,
        competency_questions_job_id: competencyQuestionsJob.job_id,
        session_id: updatedSession.session_id,
        ontology_bootstrap_job_id: ontologyBootstrap.job_id,
        ufo_projection_job_id: ufoProjection.job_id,
        semantic_ground_job_id: rerunGround.job_id,
        use_llm_enhancer: false,
      });
      setAnswersJob(rerunAnswers);
      setQnaResponses([]);
    }
  }

  return (
    <div className="page-grid">
      <section className="card">
        <div className="card-header">
          <h3 className="card-title">Semantic ground</h3>
          <p className="card-subtitle">This stage closes the formal v1 pipeline: the bridge, KB, bootstrap, UFO, and evidence are connected inside an explicit artifact of their own.</p>
        </div>
        <div className="stats-grid">
          <div className="stat-card"><span className="summary-label">Formal links</span><strong>{job.link_count}</strong></div>
          <div className="stat-card"><span className="summary-label">Condition checks</span><strong>{job.condition_assessments.length}</strong></div>
          <div className="stat-card"><span className="summary-label">Open gaps</span><strong>{job.gaps.length}</strong></div>
          <div className="stat-card"><span className="summary-label">Closure status</span><strong>{job.closure_status}</strong></div>
          <div className="stat-card"><span className="summary-label">Bootstrap</span><strong>{job.ontology_bootstrap_job_id}</strong></div>
          <div className="stat-card"><span className="summary-label">UFO projection</span><strong>{job.ufo_projection_job_id}</strong></div>
        </div>
      </section>
      <section className="card">
        <div className="button-row">
          <button type="button" className="button-ghost" onClick={() => onToggleExpanded(linksKey)}>
            {expandedKeys[linksKey] ? "Show fewer links" : "View more links"}
          </button>
          <button type="button" className="button-ghost" onClick={() => onToggleExpanded(conditionsKey)}>
            {expandedKeys[conditionsKey] ? "Show fewer condition checks" : "View more condition checks"}
          </button>
          <button type="button" className="button-ghost" onClick={() => onToggleExpanded(gapsKey)}>
            {expandedKeys[gapsKey] ? "Show fewer gaps" : "View more gaps"}
          </button>
        </div>
        <div className="page-grid">
          {visibleLinks.map((link) => (
            <article key={link.link_id} className="list-card">
              <div className="list-card-header"><strong>{link.criterion_id}</strong><span>{link.grounding_verdict}</span></div>
              <p><strong>Question:</strong> {link.question_id}</p>
              <p><strong>Concept IDs:</strong> {link.concept_ids.join(", ")}</p>
              <p><strong>Evidence IDs:</strong> {link.evidence_ids.join(", ")}</p>
              <p><strong>Satisfied:</strong> {link.satisfied_condition_ids.join(", ") || "None"}</p>
              <p><strong>Missing:</strong> {link.missing_condition_ids.join(", ") || "None"}</p>
              {link.contradictory_condition_ids.length ? <p><strong>Contradictory:</strong> {link.contradictory_condition_ids.join(", ")}</p> : null}
            </article>
          ))}
        </div>
      </section>
      <section className="card">
        <div className="page-grid two-col">
          <article className="artifact-block">
            <div className="artifact-header"><h4>Condition assessments</h4></div>
            <div className="page-grid">
              {visibleConditions.map((condition) => (
                <article key={`${condition.criterion_id}:${condition.condition_id}`} className="list-card compact">
                  <div className="list-card-header"><strong>{condition.condition_id}</strong><span>{condition.status}</span></div>
                  <p><strong>Predicate:</strong> {condition.predicate}</p>
                  <p><strong>Expected:</strong> {condition.expected_value}</p>
                  <p>{condition.explanation}</p>
                  <p className="muted-copy"><strong>Basis:</strong> {condition.assessment_basis}</p>
                  <p className="muted-copy"><strong>Matched terms:</strong> {condition.matched_terms.join(", ") || "None"}</p>
                </article>
              ))}
            </div>
          </article>
          <article className="artifact-block">
            <div className="artifact-header"><h4>Formal gaps and clarification</h4></div>
            <div className="page-grid">
              {visibleGaps.map((gap) => (
                <article key={gap.gap_id} className="list-card compact">
                  <div className="list-card-header"><strong>{gap.gap_type}</strong><span>{gap.severity}</span></div>
                  <p>{gap.description}</p>
                  <p className="muted-copy">{gap.why_it_blocks_closure}</p>
                  {gap.expected_after_state ? <p className="muted-copy"><strong>After resolution:</strong> {gap.expected_after_state}</p> : null}
                </article>
              ))}
              {clarificationJob?.prompts.length ? clarificationJob.prompts.map((prompt) => (
                <article key={prompt.prompt_id} className="list-card compact">
                  <div className="list-card-header"><strong>{prompt.question}</strong><span>{prompt.status}</span></div>
                  <p>{prompt.why_ambiguous}</p>
                  <p><strong>Recommended:</strong> {prompt.recommended_option ?? "None"}</p>
                  <p className="muted-copy"><strong>Options:</strong> {prompt.options.join(" | ") || "None"}</p>
                  {prompt.formal_rule ? <p className="muted-copy"><strong>Formal rule:</strong> {prompt.formal_rule}</p> : null}
                  {prompt.expected_after_state ? <p className="muted-copy"><strong>Expected effect:</strong> {prompt.expected_after_state}</p> : null}
                  {prompt.affected_stages.length ? <p className="muted-copy"><strong>Rerun stages:</strong> {prompt.affected_stages.join(" -> ")}</p> : null}
                  {prompt.status === "open" && prompt.recommended_option ? (
                    <div className="button-row">
                      <button type="button" className="button-secondary" onClick={() => void handleClarificationAccept(prompt)}>
                        Accept and rerun affected layers
                      </button>
                    </div>
                  ) : null}
                </article>
              )) : job.ambiguities.length === 0 ? (
                <article className="list-card compact"><p>No unresolved grounding ambiguities were carried into this stage.</p></article>
              ) : job.ambiguities.map((ambiguity) => (
                <article key={ambiguity.ambiguity_id} className="list-card compact">
                  <div className="list-card-header"><strong>{ambiguity.question}</strong><span>{ambiguity.category}</span></div>
                  <p>{ambiguity.why_ambiguous}</p>
                  <p><strong>Recommended:</strong> {ambiguity.recommended_option ?? "None"}</p>
                  <p className="muted-copy"><strong>Options:</strong> {ambiguity.options.join(" | ")}</p>
                </article>
              ))}
            </div>
          </article>
        </div>
      </section>
      <section className="card">
        <div className="page-grid two-col">
          <article className="artifact-block"><div className="artifact-header"><h4>Grounding report</h4></div><ArtifactDisclosure label="View grounding report" content={prettyJson(job.semantic_ground_report)} /></article>
          <article className="artifact-block"><div className="artifact-header"><h4>Semantic ground Prolog</h4></div><ArtifactDisclosure label="View grounding Prolog" content={job.semantic_ground_prolog_content} /></article>
        </div>
      </section>
    </div>
  );
}

function CompetencyQuestionsStepView(props: { job: GenerateCompetencyQuestionsJobResponse | null }) {
  const { job } = props;
  if (!job) return <EmptyStepCard title="Competency questions have not been generated yet" description="They will be derived automatically from the knowledge base." />;
  return (
    <div className="page-grid">
      <section className="card">
        <div className="card-header">
          <h3 className="card-title">Competency questions</h3>
          <p className="card-subtitle">These operational questions open the framework's deterministic answer stage.</p>
        </div>
        <div className="stats-grid">
          <div className="stat-card"><span className="summary-label">Questions</span><strong>{job.question_count}</strong></div>
          <div className="stat-card"><span className="summary-label">Knowledge base</span><strong>{job.knowledge_base_id}</strong></div>
        </div>
      </section>
      <section className="card">
        <div className="page-grid">
          {job.questions.map((question) => (
            <article key={question.question_id} className="list-card">
              <div className="list-card-header"><strong>{question.question}</strong><span>{question.criterion_id}</span></div>
              <p><strong>Intent:</strong> {question.intent}</p>
              <p><strong>Target entities:</strong> {question.target_entity_ids.join(", ") || "None"}</p>
              <p><strong>Required conditions:</strong> {question.required_condition_ids.join(", ") || "None"}</p>
              <p><strong>Covered contracts:</strong> {question.contracts_covered.join(", ")}</p>
              <p><strong>Evidence:</strong> {question.evidence_count}</p>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}

function AnswersStepView(props: { job: GenerateAnswersJobResponse | null }) {
  const { job } = props;
  if (!job) return <EmptyStepCard title="Answers have not been generated yet" description="They are produced at the end of the automatic pipeline without LLM enhancement." />;
  return (
    <div className="page-grid">
      <section className="card">
        <div className="card-header">
          <h3 className="card-title">Deterministic answers</h3>
          <p className="card-subtitle">This is the framework's official answer layer. It uses the knowledge base, competency questions, and the formal pipeline without delegating the main logic to the LLM.</p>
        </div>
        <div className="stats-grid">
          <div className="stat-card"><span className="summary-label">Answers</span><strong>{job.answer_count}</strong></div>
          <div className="stat-card"><span className="summary-label">Formal grounding</span><strong>{job.semantic_ground_job_id ?? "Not used"}</strong></div>
          <div className="stat-card"><span className="summary-label">LLM enhancer</span><strong>{job.llm_enhancement_applied ? "Applied" : "Disabled in this stage"}</strong></div>
        </div>
      </section>
      <section className="card">
        <div className="page-grid">
          {job.answers.map((answer) => (
            <article key={answer.answer_id} className="answer-card">
              <div className="answer-card-header">
                <h4>{answer.question}</h4>
                <div className="pill-row">
                  <span className="pill pill-ok">{answer.answer_status}</span>
                  <span className="pill pill-neutral">{answer.user_need_alignment}</span>
                </div>
              </div>
              <p>{answer.answer_summary}</p>
              <p className="muted-copy">{answer.rationale}</p>
              {answer.formal_rationale ? <p className="muted-copy">{answer.formal_rationale}</p> : null}
              <div className="pill-row">
                {answer.formal_artifacts_used.map((artifact) => <span key={artifact} className="pill pill-neutral">{artifact}</span>)}
              </div>
              <div className="page-grid">
                {answer.evidences.map((evidence) => (
                  <article key={evidence.evidence_id} className="list-card compact">
                    <div className="list-card-header"><strong>{evidence.clause_title}</strong><span>{evidence.contract_id}</span></div>
                    <p>{evidence.evidence_excerpt}</p>
                  </article>
                ))}
              </div>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}

