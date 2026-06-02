import { useEffect, useMemo, useState } from "react";

import { getSemanticBridgeJob, startSemanticBridge } from "../lib/api";
import type { SemanticBridgeJobResponse } from "../lib/schemas";
import { EmptyState, KeyValueGrid, SectionCard, StagePage, StatusBanner } from "../ui/components";

interface SemanticBridgePageProps {
  semanticRequirementsJobId?: string;
  onJobCreated?: (job: SemanticBridgeJobResponse) => void;
}

export function SemanticBridgePage(props: SemanticBridgePageProps) {
  const [semanticRequirementsJobId, setSemanticRequirementsJobId] = useState(
    props.semanticRequirementsJobId ?? "",
  );
  const [job, setJob] = useState<SemanticBridgeJobResponse | null>(null);
  const [status, setStatus] = useState("Ready to generate the semantic bridge.");

  useEffect(() => {
    setSemanticRequirementsJobId(props.semanticRequirementsJobId ?? "");
  }, [props.semanticRequirementsJobId]);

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

  async function handleStartBridge() {
    setStatus("Generating the semantic bridge...");
    try {
      const created = await startSemanticBridge({
        semantic_requirements_job_id: semanticRequirementsJobId,
      });
      setJob(created);
      props.onJobCreated?.(created);
      setStatus(`Semantic bridge completed with job ${created.job_id}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not generate the semantic bridge.");
    }
  }

  async function handleRefresh() {
    if (!job) {
      return;
    }
    setStatus("Refreshing the semantic bridge result...");
    try {
      const refreshed = await getSemanticBridgeJob(job.job_id);
      setJob(refreshed);
      props.onJobCreated?.(refreshed);
      setStatus(`Job ${refreshed.job_id} is ${refreshed.status}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not refresh the semantic bridge.");
    }
  }

  return (
    <StagePage
      eyebrow="Phase 3 · generate_semantic_bridge"
      title="Turn requirements into traceable criteria"
      description="The semantic bridge takes the question frames from the previous stage and converts them into interpretable criteria, signatures, and semantic cues that guide the knowledge base and answers."
    >
      <div className="page-grid hero-split">
        <SectionCard
          title="Input and execution"
          subtitle="This stage is the bridge between semantic extraction and the knowledge-base consolidation phase."
        >
          <div className="feature-grid">
            <div className="feature-card">
              <span className="meta-label">Expected input</span>
              <strong>Semantic Requirements Job ID</strong>
              <span className="subtle-note">Use the job generated in the previous screen to keep the same case chain intact.</span>
            </div>
            <div className="feature-card">
              <span className="meta-label">Primary output</span>
              <strong>Criteria and signatures</strong>
              <span className="subtle-note">These objects will guide how the KB finds evidence later on.</span>
            </div>
          </div>

          <div className="form-grid">
            <label className="field">
              <span className="field-label">Semantic Requirements Job ID</span>
              <input
                value={semanticRequirementsJobId}
                onChange={(event) => setSemanticRequirementsJobId(event.target.value)}
                className="input"
                placeholder="Semantic Requirements Job ID"
              />
            </label>
            <div className="button-row">
              <button
                type="button"
                className="button-primary"
                disabled={!semanticRequirementsJobId}
                onClick={handleStartBridge}
              >
                Generate semantic bridge
              </button>
              <button type="button" className="button-secondary" onClick={handleRefresh} disabled={!job}>
                Refresh result
              </button>
            </div>
          </div>
        </SectionCard>

        <div className="hero-metrics">
          <div className="hero-metric">
            <span className="meta-label">Input job</span>
            <strong>{semanticRequirementsJobId ? "1" : "0"}</strong>
            <span>{semanticRequirementsJobId ? "ID received and ready to generate." : "Waiting for the previous stage job."}</span>
          </div>
          <div className="hero-metric">
            <span className="meta-label">Criteria</span>
            <strong>{job?.criterion_count ?? 0}</strong>
            <span>Measure of how many operational focus areas were extracted from the case.</span>
          </div>
          <div className="hero-metric">
            <span className="meta-label">Signatures</span>
            <strong>{job?.signature_count ?? 0}</strong>
            <span>Semantic cues that later help locate evidence in the knowledge base.</span>
          </div>
        </div>
      </div>

      <SectionCard
        title="Status and artifact"
        subtitle="Use this block to quickly validate whether the stage finished, how many objects were generated, and where the artifact was saved."
      >
        <StatusBanner tone={statusTone}>{status}</StatusBanner>
        {job ? (
          <KeyValueGrid
            items={[
              { label: "Job ID", value: job.job_id },
              { label: "Artifact", value: job.semantic_bridge_path },
              { label: "Criteria", value: job.criterion_count },
              { label: "Signatures", value: job.signature_count },
            ]}
          />
        ) : (
          <EmptyState
            title="No result yet"
            description="As soon as the semantic bridge is generated, the artifact path and metrics will appear here."
          />
        )}
      </SectionCard>

      <SectionCard
        title="Operational criteria"
        subtitle="Here you review what the framework will look for or answer in the following stages. The presentation highlights traceability, intent, and origin."
      >
        {job ? (
          <div className="list-grid">
            {job.criteria.map((criterion) => (
              <article className="artifact-card" key={criterion.criterion_id}>
                <strong className="artifact-card-title">{criterion.label}</strong>
                <div className="pill-row">
                  <span className="pill">{criterion.criterion_id}</span>
                  <span className="pill">{criterion.intent}</span>
                </div>
                <KeyValueGrid
                  items={[
                    { label: "Source question", value: criterion.question_id },
                    {
                      label: "Target concepts",
                      value: criterion.target_concepts.length
                        ? criterion.target_concepts.join(", ")
                        : "No explicit concept",
                    },
                  ]}
                />
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No criterion available"
            description="Generate the semantic bridge to view this stage's operational criteria."
          />
        )}
      </SectionCard>

      <SectionCard
        title="Signatures and semantic cues"
        subtitle="These signatures help the framework recognize important themes, actions, and aliases in the contracts."
      >
        {job ? (
          <div className="list-grid">
            {job.signatures.map((signature) => (
              <article className="artifact-card" key={signature.criterion_id}>
                <strong className="artifact-card-title">{signature.criterion_id}</strong>
                <div className="key-value">
                  <div className="key-value-row">
                    <span className="key-value-label">Topic tags</span>
                    <div className="token-cloud">
                      {signature.topic_tags.map((item) => (
                        <span className="pill" key={`topic-${signature.criterion_id}-${item}`}>
                          {item}
                        </span>
                      ))}
                    </div>
                  </div>
                  <div className="key-value-row">
                    <span className="key-value-label">Action tags</span>
                    <div className="token-cloud">
                      {signature.action_tags.map((item) => (
                        <span className="pill" key={`action-${signature.criterion_id}-${item}`}>
                          {item}
                        </span>
                      ))}
                    </div>
                  </div>
                  <div className="key-value-row">
                    <span className="key-value-label">Aliases</span>
                    <div className="token-cloud">
                      {signature.aliases.map((item) => (
                        <span className="pill" key={`alias-${signature.criterion_id}-${item}`}>
                          {item}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No signature available"
            description="Signatures appear here after the generation finishes successfully."
          />
        )}
      </SectionCard>
    </StagePage>
  );
}
