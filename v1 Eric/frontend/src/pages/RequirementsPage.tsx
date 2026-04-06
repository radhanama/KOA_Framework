import { useEffect, useMemo, useState } from "react";

import {
  getSemanticRequirementsJob,
  startSemanticRequirementsExtraction,
} from "../lib/api";
import type { SemanticRequirementsJobResponse } from "../lib/schemas";
import { EmptyState, KeyValueGrid, SectionCard, StagePage, StatusBanner } from "../ui/components";

interface RequirementsPageProps {
  sessionId?: string;
  onboardingJobId?: string;
  onExtractionCreated?: (job: SemanticRequirementsJobResponse) => void;
}

export function RequirementsPage(props: RequirementsPageProps) {
  const [sessionId, setSessionId] = useState(props.sessionId ?? "");
  const [onboardingJobId, setOnboardingJobId] = useState(props.onboardingJobId ?? "");
  const [job, setJob] = useState<SemanticRequirementsJobResponse | null>(null);
  const [status, setStatus] = useState("Ready to extract semantic requirements.");

  useEffect(() => {
    setSessionId(props.sessionId ?? "");
  }, [props.sessionId]);

  useEffect(() => {
    setOnboardingJobId(props.onboardingJobId ?? "");
  }, [props.onboardingJobId]);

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

  async function handleStartExtraction() {
    setStatus("Running semantic extraction...");
    try {
      const created = await startSemanticRequirementsExtraction({
        session_id: sessionId,
        onboarding_job_id: onboardingJobId,
      });
      setJob(created);
      props.onExtractionCreated?.(created);
      setStatus(`Extraction completed with job ${created.job_id}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not extract the requirements.");
    }
  }

  async function handleRefresh() {
    if (!job) {
      return;
    }
    setStatus("Refreshing the extraction result...");
    try {
      const refreshed = await getSemanticRequirementsJob(job.job_id);
      setJob(refreshed);
      props.onExtractionCreated?.(refreshed);
      setStatus(`Job ${refreshed.job_id} is ${refreshed.status}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not refresh the job.");
    }
  }

  return (
    <StagePage
      eyebrow="Phase 3 · extract_semantic_requirements"
      title="Turn context and onboarding into semantic questions"
      description="Here the framework combines the Phase 1 session with onboarding artifacts to produce concepts and question frames for the next analytical stages."
    >
      <div className="page-grid hero-split">
        <SectionCard
          title="Stage inputs"
          subtitle="Always use the Session ID and Onboarding Job ID from the same case to preserve flow consistency."
        >
          <div className="feature-grid">
            <div className="feature-card">
              <span className="meta-label">Expected inputs</span>
              <strong>Session + onboarding</strong>
              <span className="subtle-note">This combination connects the user need to the contracts that were already structured.</span>
            </div>
            <div className="feature-card">
              <span className="meta-label">Primary output</span>
              <strong>Concepts and question frames</strong>
              <span className="subtle-note">This artifact prepares the semantic bridge and guides the rest of the framework.</span>
            </div>
          </div>

          <div className="form-grid">
            <label className="field">
              <span className="field-label">Session ID</span>
              <input
                value={sessionId}
                onChange={(event) => setSessionId(event.target.value)}
                className="input"
                placeholder="Session ID"
              />
            </label>
            <label className="field">
              <span className="field-label">Onboarding Job ID</span>
              <input
                value={onboardingJobId}
                onChange={(event) => setOnboardingJobId(event.target.value)}
                className="input"
                placeholder="Onboarding Job ID"
              />
            </label>
            <div className="button-row">
              <button
                type="button"
                className="button-primary"
                disabled={!sessionId || !onboardingJobId}
                onClick={handleStartExtraction}
              >
                Extract requirements
              </button>
              <button type="button" className="button-secondary" onClick={handleRefresh} disabled={!job}>
                Refresh result
              </button>
            </div>
          </div>
        </SectionCard>

        <div className="hero-metrics">
          <div className="hero-metric">
            <span className="meta-label">Concepts</span>
            <strong>{job?.concept_count ?? 0}</strong>
            <span>Relevant entities, themes, and focus areas extracted for the case.</span>
          </div>
          <div className="hero-metric">
            <span className="meta-label">Question frames</span>
            <strong>{job?.question_count ?? 0}</strong>
            <span>Structured questions that will feed the semantic bridge.</span>
          </div>
          <div className="hero-metric">
            <span className="meta-label">Artifact</span>
            <strong>{job ? "1" : "0"}</strong>
            <span>{job ? "Extraction completed and ready for the next phase." : "Waiting to run."}</span>
          </div>
        </div>
      </div>

      <SectionCard
        title="Status and artifact"
        subtitle="Use this block to verify the job, confirm the counts, and copy the artifact path if you need to inspect the volume."
      >
        <StatusBanner tone={statusTone}>{status}</StatusBanner>
        {job ? (
          <KeyValueGrid
            items={[
              { label: "Job ID", value: job.job_id },
              { label: "Artifact", value: job.semantic_requirements_path },
              { label: "Concepts", value: job.concept_count },
              { label: "Questions", value: job.question_count },
            ]}
          />
        ) : (
          <EmptyState
            title="No result yet"
            description="The populated extraction will appear here after the stage finishes successfully."
          />
        )}
      </SectionCard>

      <SectionCard
        title="Extracted concepts"
        subtitle="These concepts help explain the case domain and serve as the semantic basis for the next phases."
      >
        {job ? (
          <div className="list-grid">
            {job.concepts.map((concept) => (
              <article className="artifact-card" key={concept.concept_id}>
                <strong className="artifact-card-title">{concept.label}</strong>
                <span>{concept.description}</span>
                <KeyValueGrid items={[{ label: "Source", value: concept.source }]} />
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No concept available"
            description="Run the extraction to view the concepts identified in the case."
          />
        )}
      </SectionCard>

      <SectionCard
        title="Question frames"
        subtitle="These structured questions represent what the framework will interpret and connect later in the semantic bridge."
      >
        {job ? (
          <div className="list-grid">
            {job.question_frames.map((frame) => (
              <article className="artifact-card" key={frame.question_id}>
                <strong className="artifact-card-title">{frame.question}</strong>
                <div className="pill-row">
                  <span className="pill">{frame.intent}</span>
                  <span className="pill">{frame.source}</span>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No question available"
            description="Question frames appear here as soon as the extraction finishes."
          />
        )}
      </SectionCard>
    </StagePage>
  );
}
