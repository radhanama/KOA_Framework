import { useEffect, useMemo, useState } from "react";

import {
  getKnowledgeBase,
  getKnowledgeBaseGenerationJob,
  startKnowledgeBaseGeneration,
} from "../lib/api";
import type {
  GenerateKnowledgeBaseJobResponse,
  KnowledgeBaseDocument,
} from "../lib/schemas";
import { EmptyState, KeyValueGrid, SectionCard, StagePage, StatusBanner } from "../ui/components";

interface KnowledgeBasePageProps {
  onboardingJobId?: string;
  semanticBridgeJobId?: string;
  onJobCreated?: (job: GenerateKnowledgeBaseJobResponse) => void;
}

export function KnowledgeBasePage(props: KnowledgeBasePageProps) {
  const [onboardingJobId, setOnboardingJobId] = useState(props.onboardingJobId ?? "");
  const [semanticBridgeJobId, setSemanticBridgeJobId] = useState(props.semanticBridgeJobId ?? "");
  const [job, setJob] = useState<GenerateKnowledgeBaseJobResponse | null>(null);
  const [knowledgeBase, setKnowledgeBase] = useState<KnowledgeBaseDocument | null>(null);
  const [status, setStatus] = useState("Ready to consolidate the knowledge base.");

  useEffect(() => {
    setOnboardingJobId(props.onboardingJobId ?? "");
  }, [props.onboardingJobId]);

  useEffect(() => {
    setSemanticBridgeJobId(props.semanticBridgeJobId ?? "");
  }, [props.semanticBridgeJobId]);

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

  async function loadKnowledgeBase(knowledgeBaseId: string) {
    const document = await getKnowledgeBase(knowledgeBaseId);
    setKnowledgeBase(document);
  }

  async function handleGenerate() {
    setStatus("Generating the knowledge base...");
    try {
      const created = await startKnowledgeBaseGeneration({
        onboarding_job_id: onboardingJobId,
        semantic_bridge_job_id: semanticBridgeJobId,
      });
      setJob(created);
      props.onJobCreated?.(created);
      await loadKnowledgeBase(created.knowledge_base_id);
      setStatus(`Knowledge base completed with job ${created.job_id}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not generate the knowledge base.");
    }
  }

  async function handleRefresh() {
    if (!job) {
      return;
    }
    setStatus("Refreshing the knowledge base...");
    try {
      const refreshed = await getKnowledgeBaseGenerationJob(job.job_id);
      setJob(refreshed);
      await loadKnowledgeBase(refreshed.knowledge_base_id);
      setStatus(`Job ${refreshed.job_id} is ${refreshed.status}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not refresh the knowledge base.");
    }
  }

  return (
    <StagePage
      eyebrow="Phase 4 · generate_knowledge_base"
      title="Consolidate the analytical case view"
      description="The knowledge base combines onboarding and the semantic bridge into a persisted structure with contracts, criteria, and baseline evidence. It is the central hotspot for the next analytical phases."
    >
      <div className="page-grid two-col">
        <SectionCard title="Inputs" subtitle="Use the onboarding and semantic bridge artifacts from the same case.">
          <div className="form-grid">
            <label className="field">
              <span className="field-label">Onboarding Job ID</span>
              <input
                value={onboardingJobId}
                onChange={(event) => setOnboardingJobId(event.target.value)}
                className="input"
                placeholder="Onboarding Job ID"
              />
            </label>
            <label className="field">
              <span className="field-label">Semantic Bridge Job ID</span>
              <input
                value={semanticBridgeJobId}
                onChange={(event) => setSemanticBridgeJobId(event.target.value)}
                className="input"
                placeholder="Semantic Bridge Job ID"
              />
            </label>
            <div className="button-row">
              <button
                type="button"
                className="button-primary"
                disabled={!onboardingJobId || !semanticBridgeJobId}
                onClick={handleGenerate}
              >
                Generate knowledge base
              </button>
              <button type="button" className="button-secondary" onClick={handleRefresh} disabled={!job}>
                Refresh result
              </button>
            </div>
          </div>
        </SectionCard>

        <SectionCard title="Status and manifest" subtitle="The knowledge base identifier will be reused in later stages.">
          <StatusBanner tone={statusTone}>{status}</StatusBanner>
          {job ? (
            <KeyValueGrid
              items={[
                { label: "Job ID", value: job.job_id },
                { label: "Knowledge Base ID", value: job.knowledge_base_id },
                { label: "Artifact", value: job.knowledge_base_path },
                { label: "Evidence", value: job.evidence_count },
              ]}
            />
          ) : (
            <EmptyState title="No KB yet" description="The consolidated knowledge base will appear here after generation." />
          )}
        </SectionCard>
      </div>

      {knowledgeBase ? (
        <>
          <SectionCard title="Manifest" subtitle="Summary of the KB composition and its source artifacts.">
            <div className="summary-grid">
              <div className="summary-card">
                <span className="meta-label">Contracts</span>
                <strong className="stat-value">{knowledgeBase.manifest.contract_count}</strong>
              </div>
              <div className="summary-card">
                <span className="meta-label">Criteria</span>
                <strong className="stat-value">{knowledgeBase.manifest.criterion_count}</strong>
              </div>
              <div className="summary-card">
                <span className="meta-label">Evidence</span>
                <strong className="stat-value">{knowledgeBase.manifest.evidence_count}</strong>
              </div>
            </div>
            <KeyValueGrid
              items={[
                { label: "Onboarding", value: knowledgeBase.manifest.onboarding_job_id },
                { label: "Semantic bridge", value: knowledgeBase.manifest.semantic_bridge_job_id },
                { label: "Semantic requirements", value: knowledgeBase.manifest.semantic_requirements_job_id },
                { label: "Adapters", value: knowledgeBase.manifest.adapter_ids.join(", ") },
              ]}
            />
          </SectionCard>

          <SectionCard title="Contracts" subtitle="Condensed view of the contracts included in the KB.">
            <div className="list-grid">
              {knowledgeBase.contracts.map((contract) => (
                <article className="result-card" key={contract.contract_id}>
                  <strong>{contract.contract_id}</strong>
                  <div className="pill-row">
                    <span className="pill">{contract.file_type.toUpperCase()}</span>
                    <span className="pill">{contract.clause_count} clauses</span>
                    <span className="pill">{contract.matched_criteria.length} criteria</span>
                  </div>
                  <span>{contract.source_name}</span>
                </article>
              ))}
            </div>
          </SectionCard>

          <SectionCard title="Criteria" subtitle="Consolidated criteria ready to generate questions and answers.">
            <div className="list-grid">
              {knowledgeBase.criteria.map((criterion) => (
                <article className="result-card" key={criterion.criterion_id}>
                  <strong>{criterion.label}</strong>
                  <div className="pill-row">
                    <span className="pill">{criterion.intent}</span>
                    <span className="pill">{criterion.evidence_count} evidence items</span>
                  </div>
                  <span>ID: {criterion.criterion_id}</span>
                </article>
              ))}
            </div>
          </SectionCard>

          <SectionCard title="Baseline evidence" subtitle="Initial excerpts that support the criteria inside the KB.">
            <div className="list-grid">
              {knowledgeBase.evidences.slice(0, 12).map((evidence) => (
                <article className="result-card" key={evidence.evidence_id}>
                  <strong>{evidence.clause_title}</strong>
                  <div className="pill-row">
                    <span className="pill">{evidence.contract_id}</span>
                    <span className="pill">{evidence.criterion_id}</span>
                  </div>
                  <span>{evidence.evidence_excerpt}</span>
                </article>
              ))}
            </div>
          </SectionCard>
        </>
      ) : (
        <SectionCard title="Knowledge base not generated yet" subtitle="When this stage finishes, the KB will appear here in an organized and inspection-ready format.">
          <EmptyState title="No data to display" description="Run the stage with a valid onboarding job and semantic bridge." />
        </SectionCard>
      )}
    </StagePage>
  );
}
