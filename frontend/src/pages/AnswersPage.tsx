import { useEffect, useMemo, useState } from "react";

import { getAnswersJob, startAnswersGeneration } from "../lib/api";
import type {
  EnhancementStyle,
  GenerateAnswersJobResponse,
  ProviderId,
} from "../lib/schemas";
import { EmptyState, KeyValueGrid, SectionCard, StagePage, StatusBanner } from "../ui/components";

interface AnswersPageProps {
  sessionId?: string;
  sessionProvider?: ProviderId;
  sessionHasApiKey?: boolean;
  knowledgeBaseId?: string;
  competencyQuestionsJobId?: string;
  onJobCreated?: (job: GenerateAnswersJobResponse) => void;
}

const styleOptions: Array<{ value: EnhancementStyle; label: string }> = [
  { value: "short", label: "Short" },
  { value: "detailed", label: "Detailed" },
  { value: "executive", label: "Executive" },
  { value: "technical", label: "Technical" },
];

export function AnswersPage(props: AnswersPageProps) {
  const [sessionId, setSessionId] = useState(props.sessionId ?? "");
  const [knowledgeBaseId, setKnowledgeBaseId] = useState(props.knowledgeBaseId ?? "");
  const [competencyQuestionsJobId, setCompetencyQuestionsJobId] = useState(
    props.competencyQuestionsJobId ?? "",
  );
  const [useEnhancer, setUseEnhancer] = useState(props.sessionHasApiKey ?? false);
  const [enhancementStyle, setEnhancementStyle] = useState<EnhancementStyle>("detailed");
  const [job, setJob] = useState<GenerateAnswersJobResponse | null>(null);
  const [status, setStatus] = useState("Ready to generate answers.");

  useEffect(() => {
    setSessionId(props.sessionId ?? "");
  }, [props.sessionId]);

  useEffect(() => {
    setKnowledgeBaseId(props.knowledgeBaseId ?? "");
  }, [props.knowledgeBaseId]);

  useEffect(() => {
    setCompetencyQuestionsJobId(props.competencyQuestionsJobId ?? "");
  }, [props.competencyQuestionsJobId]);

  useEffect(() => {
    setUseEnhancer(props.sessionHasApiKey ?? false);
  }, [props.sessionHasApiKey]);

  const statusTone = useMemo(() => {
    const normalized = status.toLowerCase();
    if (normalized.includes("completed")) {
      return "success" as const;
    }
    if (normalized.includes("could not")) {
      return "danger" as const;
    }
    return "neutral" as const;
  }, [status]);

  async function handleGenerate() {
    setStatus("Generating deterministic answers and, if enabled, applying the LLM enhancer...");
    try {
      const created = await startAnswersGeneration({
        session_id: sessionId,
        knowledge_base_id: knowledgeBaseId,
        competency_questions_job_id: competencyQuestionsJobId,
        use_llm_enhancer: useEnhancer,
        enhancement_style: enhancementStyle,
      });
      setJob(created);
      props.onJobCreated?.(created);
      if (created.llm_enhancement_applied) {
        setStatus(`Answers completed with LLM enhancement via ${created.llm_provider} (${created.llm_model}).`);
      } else if (created.llm_enhancement_requested) {
        setStatus("Answers completed. The enhancer was requested, but the final response stayed in the deterministic version.");
      } else {
        setStatus(`Answers completed with job ${created.job_id}.`);
      }
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not generate the answers.");
    }
  }

  async function handleRefresh() {
    if (!job) {
      return;
    }
    setStatus("Refreshing the answers result...");
    try {
      const refreshed = await getAnswersJob(job.job_id);
      setJob(refreshed);
      props.onJobCreated?.(refreshed);
      setStatus(`Job ${refreshed.job_id} is ${refreshed.status}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not refresh the answers.");
    }
  }

  return (
    <StagePage
      eyebrow="Phases 5 and 7 · generate_answers + answer_enhancer"
      title="Answer from the artifacts and optionally improve the reading with an LLM"
      description="The deterministic answer remains the framework's official base. If the session has an API key, you can enable a lightweight enhancer to rewrite the answer, explain the evidence more clearly, and suggest next questions."
    >
      <div className="page-grid two-col">
        <SectionCard title="Inputs" subtitle="Use the session, the knowledge base, and the competency questions job from the same case.">
          <div className="form-grid">
            <label className="field">
              <span className="field-label">Session ID</span>
              <input value={sessionId} onChange={(event) => setSessionId(event.target.value)} className="input" placeholder="Session ID" />
            </label>
            <label className="field">
              <span className="field-label">Knowledge Base ID</span>
              <input value={knowledgeBaseId} onChange={(event) => setKnowledgeBaseId(event.target.value)} className="input" placeholder="Knowledge Base ID" />
            </label>
            <label className="field">
              <span className="field-label">Competency Questions Job ID</span>
              <input
                value={competencyQuestionsJobId}
                onChange={(event) => setCompetencyQuestionsJobId(event.target.value)}
                className="input"
                placeholder="Competency Questions Job ID"
              />
            </label>
          </div>
        </SectionCard>

        <SectionCard title="LLM enhancement" subtitle="Optional. It only runs when the session was created with an API key.">
          <div className="form-grid">
            <div className="summary-card">
              <span className="meta-label">Availability</span>
              <strong>
                {props.sessionHasApiKey
                  ? `Available for ${props.sessionProvider ?? "the current provider"}`
                  : "Unavailable without an API key"}
              </strong>
              <span>
                {props.sessionHasApiKey
                  ? "The backend automatically chooses the smallest configured model for this provider."
                  : "Without a key, the system keeps the current deterministic answers."}
              </span>
            </div>
            <label className="checkbox-card">
              <input
                type="checkbox"
                checked={useEnhancer}
                disabled={!props.sessionHasApiKey}
                onChange={(event) => setUseEnhancer(event.target.checked)}
              />
              <div className="key-value">
                <div className="key-value-row">
                  <span className="key-value-label">Enable enhancer</span>
                  <span className="key-value-value">
                    Rewrites the answer in more natural language without replacing the deterministic base.
                  </span>
                </div>
              </div>
            </label>
            <label className="field">
              <span className="field-label">Enhanced answer style</span>
              <select
                value={enhancementStyle}
                onChange={(event) => setEnhancementStyle(event.target.value as EnhancementStyle)}
                className="select"
                disabled={!props.sessionHasApiKey}
              >
                {styleOptions.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
            <div className="button-row">
              <button
                type="button"
                className="button-primary"
                disabled={!sessionId || !knowledgeBaseId || !competencyQuestionsJobId}
                onClick={handleGenerate}
              >
                Generate answers
              </button>
              <button type="button" className="button-secondary" onClick={handleRefresh} disabled={!job}>
                Refresh result
              </button>
            </div>
          </div>
        </SectionCard>
      </div>

      <SectionCard title="Summary" subtitle="Here you can see whether the stage finished, whether the enhancer ran, and which artifacts were generated.">
        <StatusBanner tone={statusTone}>{status}</StatusBanner>
        {job?.llm_enhancement_requested && !job.llm_enhancement_applied ? (
          <StatusBanner tone="warning">
            The LLM enhancer was requested but not applied. The system kept the deterministic answer.
            Reason: {job.llm_notes[job.llm_notes.length - 1] ?? "unspecified failure"}
          </StatusBanner>
        ) : null}
        {job ? (
          <KeyValueGrid
            items={[
              { label: "Main artifact", value: job.answers_path },
              { label: "Enhancer artifact", value: job.enhancement_artifact_path ?? "Not generated" },
              { label: "Count", value: job.answer_count },
              { label: "Knowledge Base ID", value: job.knowledge_base_id },
              { label: "Session ID", value: job.session_id },
              { label: "Enhancer requested", value: job.llm_enhancement_requested ? "Yes" : "No" },
              { label: "Enhancer applied", value: job.llm_enhancement_applied ? "Yes" : "No" },
              { label: "Provider", value: job.llm_provider ?? "Not applicable" },
              { label: "Lightweight model", value: job.llm_model ?? "Not applicable" },
              { label: "Style", value: job.enhancement_style ?? "Not applicable" },
            ]}
          />
        ) : (
          <EmptyState title="No answers yet" description="The answers will appear here once the stage has run." />
        )}
      </SectionCard>

      <SectionCard title="Answers" subtitle="The original answer remains visible. When the enhancer is active, the enriched version appears right below it.">
        {job ? (
          <div className="list-grid">
            {job.answers.map((answer) => (
              <article className="result-card" key={answer.answer_id}>
                <strong>{answer.question}</strong>
                <div className="pill-row">
                  <span className={`pill${answer.answer_status === "supported" ? " success" : answer.answer_status === "partial" ? " warning" : " danger"}`}>
                    {answer.answer_status}
                  </span>
                  <span className="pill">{answer.user_need_alignment}</span>
                  <span className="pill">{answer.criterion_id}</span>
                </div>

                <div className="summary-card">
                  <span className="meta-label">Base answer</span>
                  <strong>{answer.answer_summary}</strong>
                  <span>{answer.rationale}</span>
                </div>

                {answer.enriched_answer ? (
                  <div className="summary-card">
                    <span className="meta-label">LLM-enriched version</span>
                    <strong>{answer.enriched_answer.enhanced_answer}</strong>
                    <span>{answer.enriched_answer.evidence_explanation}</span>
                    {answer.enriched_answer.artifact_summary ? (
                      <>
                        <span className="key-value-label">Artifact summary</span>
                        <span>{answer.enriched_answer.artifact_summary}</span>
                      </>
                    ) : null}
                    {answer.enriched_answer.suggested_next_questions.length > 0 ? (
                      <>
                        <span className="key-value-label">Suggested next questions</span>
                        <div className="pill-row">
                          {answer.enriched_answer.suggested_next_questions.map((item) => (
                            <span className="pill" key={item}>
                              {item}
                            </span>
                          ))}
                        </div>
                      </>
                    ) : null}
                  </div>
                ) : null}

                <span className="key-value-label">Artifacts used</span>
                <span>{answer.artifacts_used.join(", ")}</span>
                <span className="key-value-label">Contracts considered</span>
                <span>{answer.contracts_considered.join(", ") || "none"}</span>

                {answer.evidences.length > 0 ? (
                  <div className="list-grid">
                    {answer.evidences.map((evidence) => (
                      <div className="summary-card" key={evidence.evidence_id}>
                        <strong>{evidence.clause_title}</strong>
                        <span>
                          {evidence.contract_id} · {evidence.source_name}
                        </span>
                        <span>{evidence.evidence_excerpt}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <EmptyState title="No linked evidence" description="This answer has not yet found enough support in the current knowledge base." />
                )}
              </article>
            ))}
          </div>
        ) : (
          <EmptyState title="No generated answers" description="Run the stage with the three required identifiers filled in to view the answers." />
        )}
      </SectionCard>

      {job?.llm_notes.length ? (
        <SectionCard title="Enhancer notes" subtitle="This block makes it explicit when the optional LLM layer ran and when it was skipped or failed.">
          <div className="list-grid">
            {job.llm_notes.map((note) => (
              <div className="summary-card" key={note}>
                <span>{note}</span>
              </div>
            ))}
          </div>
        </SectionCard>
      ) : null}
    </StagePage>
  );
}
