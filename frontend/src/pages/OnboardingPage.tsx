import { useEffect, useMemo, useState } from "react";

import { getOnboardingJob, listSources, startOnboarding } from "../lib/api";
import type { OnboardingJobResponse, SourceRecord } from "../lib/schemas";
import { EmptyState, KeyValueGrid, SectionCard, StagePage, StatusBanner } from "../ui/components";

interface OnboardingPageProps {
  onJobCreated?: (job: OnboardingJobResponse) => void;
}

export function OnboardingPage(props: OnboardingPageProps) {
  const [selectedSource, setSelectedSource] = useState<SourceRecord | null>(null);
  const [job, setJob] = useState<OnboardingJobResponse | null>(null);
  const [status, setStatus] = useState("Loading the current selection...");

  useEffect(() => {
    void refreshSelection();
  }, []);

  const statusTone = useMemo(() => {
    const normalized = status.toLowerCase();
    if (normalized.includes("completed") || normalized.includes("success")) {
      return "success" as const;
    }
    if (normalized.includes("could not")) {
      return "danger" as const;
    }
    return "neutral" as const;
  }, [status]);

  async function refreshSelection() {
    try {
      const sources = await listSources();
      const active = sources.find((source) => source.is_selected) ?? null;
      setSelectedSource(active);
      setStatus(active ? "Selection loaded." : "No source has been selected yet.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not load the selection.");
    }
  }

  async function handleStartOnboarding() {
    if (!selectedSource) {
      return;
    }

    setStatus("Running onboarding for the selected contracts...");
    try {
      const createdJob = await startOnboarding({
        source_id: selectedSource.source_id,
        file_paths: selectedSource.selected_file_paths,
      });
      setJob(createdJob);
      props.onJobCreated?.(createdJob);
      setStatus(`Onboarding completed with job ${createdJob.job_id}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not start onboarding.");
    }
  }

  async function handleRefreshJob() {
    if (!job) {
      return;
    }

    setStatus("Refreshing the onboarding result...");
    try {
      const refreshed = await getOnboardingJob(job.job_id);
      setJob(refreshed);
      setStatus(`Job ${refreshed.job_id} is ${refreshed.status}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not refresh the job.");
    }
  }

  return (
    <StagePage
      eyebrow="Phase 2 · execute_onboarding"
      title="Structure the selected contracts"
      description="Onboarding turns the selected files into persisted artifacts: structured contracts, source links, and trust reports. This is the base that supports the next semantic stages."
    >
      <div className="page-grid two-col">
        <SectionCard
          title="Current selection"
          subtitle="Before running, confirm that the active source and file count are correct."
        >
          {selectedSource ? (
            <KeyValueGrid
              items={[
                { label: "Source", value: selectedSource.name },
                { label: "Path", value: selectedSource.path },
                { label: "Selected files", value: selectedSource.selected_file_paths.length },
              ]}
            />
          ) : (
            <EmptyState
              title="No active selection"
              description="Go back to Data sources, select the case files, and save the selection."
            />
          )}
          <div className="button-row">
            <button
              type="button"
              className="button-primary"
              disabled={!selectedSource || selectedSource.selected_file_paths.length === 0}
              onClick={handleStartOnboarding}
            >
              Start onboarding
            </button>
            <button type="button" className="button-ghost" onClick={refreshSelection}>
              Reload selection
            </button>
          </div>
        </SectionCard>

        <SectionCard
          title="Job status"
          subtitle="Use this block to track progress and capture the job ID for the next phase."
        >
          <StatusBanner tone={statusTone}>{status}</StatusBanner>
          {job ? (
            <KeyValueGrid
              items={[
                { label: "Job ID", value: job.job_id },
                { label: "Status", value: job.status },
                { label: "Artifact directory", value: job.artifact_directory },
              ]}
            />
          ) : (
            <EmptyState
              title="No job executed"
              description="The onboarding Job ID will appear here as soon as the stage is complete."
            />
          )}
          <div className="button-row">
            <button type="button" className="button-secondary" onClick={handleRefreshJob} disabled={!job}>
              Refresh job
            </button>
          </div>
        </SectionCard>
      </div>

      <SectionCard
        title="Generated artifacts"
        subtitle="Each processed contract produces three main outputs for the next stages."
      >
        {job ? (
          <div className="list-grid">
            {job.contracts.map((contract) => (
              <article className="result-card" key={contract.contract_id}>
                <strong>{contract.contract_id}</strong>
                <div className="pill-row">
                  <span className="pill">{contract.file_type.toUpperCase()}</span>
                  <span className="pill">{contract.clause_count} clauses</span>
                </div>
                <KeyValueGrid
                  items={[
                    { label: "Source file", value: contract.source_path },
                    { label: "Contract model", value: contract.contract_model_path },
                    { label: "Source links", value: contract.source_links_path },
                    { label: "Trust report", value: contract.trust_report_path },
                  ]}
                />
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No artifacts yet"
            description="After onboarding, this area shows the structured contracts and the persisted paths in the volume."
          />
        )}
      </SectionCard>
    </StagePage>
  );
}
