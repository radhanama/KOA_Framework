import { useEffect, useMemo, useState } from "react";

import {
  getCompetencyQuestionsJob,
  startCompetencyQuestionsGeneration,
} from "../lib/api";
import type { GenerateCompetencyQuestionsJobResponse } from "../lib/schemas";
import { EmptyState, KeyValueGrid, SectionCard, StagePage, StatusBanner } from "../ui/components";

interface CompetencyQuestionsPageProps {
  knowledgeBaseId?: string;
  onJobCreated?: (job: GenerateCompetencyQuestionsJobResponse) => void;
}

export function CompetencyQuestionsPage(props: CompetencyQuestionsPageProps) {
  const [knowledgeBaseId, setKnowledgeBaseId] = useState(props.knowledgeBaseId ?? "");
  const [job, setJob] = useState<GenerateCompetencyQuestionsJobResponse | null>(null);
  const [status, setStatus] = useState("Ready to generate competency questions.");

  useEffect(() => {
    setKnowledgeBaseId(props.knowledgeBaseId ?? "");
  }, [props.knowledgeBaseId]);

  const statusTone = useMemo(() => {
    if (status.toLowerCase().includes("completed")) {
      return "success" as const;
    }
    if (status.toLowerCase().includes("could not")) {
      return "danger" as const;
    }
    return "neutral" as const;
  }, [status]);

  async function handleGenerate() {
    setStatus("Generating competency questions from the knowledge base...");
    try {
      const created = await startCompetencyQuestionsGeneration({
        knowledge_base_id: knowledgeBaseId,
      });
      setJob(created);
      props.onJobCreated?.(created);
      setStatus(`Competency questions completed with job ${created.job_id}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not generate the competency questions.");
    }
  }

  async function handleRefresh() {
    if (!job) {
      return;
    }
    setStatus("Refreshing the competency questions result...");
    try {
      const refreshed = await getCompetencyQuestionsJob(job.job_id);
      setJob(refreshed);
      setStatus(`Job ${refreshed.job_id} está em ${refreshed.status}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not refresh the job.");
    }
  }

  return (
    <StagePage
      eyebrow="Phase 5 · generate_competency_questions"
      title="Generate analytical questions from the knowledge base"
      description="This stage turns the KB into clearer operational questions, connecting criteria, covered contracts, and accumulated evidence."
    >
      <div className="page-grid two-col">
        <SectionCard title="Input" subtitle="Use the Knowledge Base ID produced in Phase 4.">
          <div className="form-grid">
            <label className="field">
              <span className="field-label">Knowledge Base ID</span>
              <input
                value={knowledgeBaseId}
                onChange={(event) => setKnowledgeBaseId(event.target.value)}
                className="input"
                placeholder="Knowledge Base ID"
              />
            </label>
            <div className="button-row">
              <button
                type="button"
                className="button-primary"
                disabled={!knowledgeBaseId}
                onClick={handleGenerate}
              >
                Generate competency questions
              </button>
              <button type="button" className="button-secondary" onClick={handleRefresh} disabled={!job}>
                Refresh result
              </button>
            </div>
          </div>
        </SectionCard>

        <SectionCard title="Result summary" subtitle="Quickly validate whether the stage produced the expected set of questions.">
          <StatusBanner tone={statusTone}>{status}</StatusBanner>
          {job ? (
            <KeyValueGrid
              items={[
                { label: "Artifact", value: job.competency_questions_path },
                { label: "Quantidade", value: job.question_count },
                { label: "Knowledge Base ID", value: job.knowledge_base_id },
              ]}
            />
          ) : (
            <EmptyState title="No result yet" description="The generated questions will be listed here once the stage runs." />
          )}
        </SectionCard>
      </div>

      <SectionCard title="Generated questions" subtitle="Use this list to review whether the questions stayed consistent with the case and the KB.">
        {job ? (
          <div className="list-grid">
            {job.questions.map((question) => (
              <article className="result-card" key={question.question_id}>
                <strong>{question.question}</strong>
                <div className="pill-row">
                  <span className="pill">{question.criterion_id}</span>
                  <span className="pill">{question.intent}</span>
                  <span className="pill">{question.evidence_count} evidence item(s)</span>
                </div>
                <span>Covered contracts: {question.contracts_covered.join(", ") || "none"}</span>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState title="No generated question" description="The list will become available after a successful run." />
        )}
      </SectionCard>
    </StagePage>
  );
}
