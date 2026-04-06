import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";

import { LlmSettingsForm } from "../features/llm-settings/LlmSettingsForm";
import { UserInformationNeedsForm } from "../features/pipeline-runner/UserInformationNeedsForm";
import { createSession, fetchProviders, readSession } from "../lib/api";
import { ProviderId, ProviderOption, SessionReadResponse } from "../lib/schemas";
import { EmptyState, KeyValueGrid, SectionCard, StagePage, StatusBanner } from "../ui/components";

const defaultProviders: ProviderOption[] = [
  { id: "gemini", label: "Gemini" },
  { id: "openai", label: "OpenAI" },
  { id: "anthropic", label: "Anthropic" },
];

interface HomePageProps {
  onSessionCreated?: (session: SessionReadResponse) => void;
}

export function HomePage(props: HomePageProps) {
  const [providers, setProviders] = useState<ProviderOption[]>(defaultProviders);
  const [provider, setProvider] = useState<ProviderId>("gemini");
  const [apiKey, setApiKey] = useState("");
  const [caseName, setCaseName] = useState("BNDES end-to-end validation");
  const [userInformationNeeds, setUserInformationNeeds] = useState("");
  const [session, setSession] = useState<SessionReadResponse | null>(null);
  const [statusMessage, setStatusMessage] = useState("Fill in the initial context to open the session.");
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    void fetchProviders()
      .then((items) => setProviders(items))
      .catch(() => {
        setStatusMessage("Could not load providers from the API. Local defaults remain available.");
      });
  }, []);

  const statusTone = useMemo(() => {
    const normalized = statusMessage.toLowerCase();
    if (normalized.includes("could not") || normalized.includes("failed")) {
      return "danger" as const;
    }
    if (normalized.includes("success") || normalized.includes("created")) {
      return "success" as const;
    }
    return "neutral" as const;
  }, [statusMessage]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSubmitting(true);
    setStatusMessage("Creating the session and saving the initial context...");

    try {
      const created = await createSession({
        provider,
        api_key: apiKey,
        case_name: caseName || undefined,
        user_information_needs: userInformationNeeds,
      });
      const stored = await readSession(created.session_id);
      setSession(stored);
      props.onSessionCreated?.(stored);
      setStatusMessage(`Session ${created.session_id} created successfully.`);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unknown error";
      setStatusMessage(`Could not create the session: ${message}`);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <StagePage
      eyebrow="Phase 1 · user_information_needs"
      title="Open the session and define the case context"
      description="This stage opens the case, records the user need, and prepares the rest of the pipeline. If you are validating against the BNDES v0 flow, paste the full contents of KOA_user_information_needs_gseg.txt here."
    >
      <div className="page-grid two-col">
        <SectionCard
          title="First framework step"
          subtitle="Everything that comes next depends on the quality of this initial context."
        >
          <div className="stat-grid">
            <div className="stat-card">
              <span className="stat-label">Primary input</span>
              <span className="stat-value">User need</span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Output of this phase</span>
              <span className="stat-value">Session ID</span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Next step</span>
              <span className="stat-value">Data sources</span>
            </div>
          </div>
        </SectionCard>

        <SectionCard
          title="Quick fill guide"
          subtitle="Make the need rich and use a case name that will be easy to recognize in the next steps."
        >
          <div className="key-value">
            <div className="key-value-row">
              <span className="key-value-label">Suggested case name</span>
              <span className="key-value-value">BNDES end-to-end validation</span>
            </div>
            <div className="key-value-row">
              <span className="key-value-label">API key</span>
              <span className="key-value-value">Optional, but it enables the lightweight LLM enhancer in the final answers screen.</span>
            </div>
            <div className="key-value-row">
              <span className="key-value-label">Best practice</span>
              <span className="key-value-value">Paste the full v0 user information needs file to keep the case coherent end to end.</span>
            </div>
          </div>
        </SectionCard>
      </div>

      <form className="page-grid" onSubmit={handleSubmit}>
        <div className="page-grid two-col">
          <LlmSettingsForm
            providers={providers}
            provider={provider}
            apiKey={apiKey}
            caseName={caseName}
            onProviderChange={setProvider}
            onApiKeyChange={setApiKey}
            onCaseNameChange={setCaseName}
          />
          <UserInformationNeedsForm value={userInformationNeeds} onChange={setUserInformationNeeds} />
        </div>

        <SectionCard
          title="Run this stage"
          subtitle="Once the session is created, the Session ID is ready to be reused automatically in the following phases."
        >
          <div className="button-row">
            <button
              type="submit"
              disabled={isSubmitting || userInformationNeeds.trim().length === 0}
              className="button-primary"
            >
              {isSubmitting ? "Creating session..." : "Create session"}
            </button>
          </div>
          <StatusBanner tone={statusTone}>{statusMessage}</StatusBanner>
        </SectionCard>
      </form>

      <SectionCard
        title="Session summary"
        subtitle="Use this block to verify that the session was created with the correct data before moving on to the sources."
      >
        {session ? (
          <KeyValueGrid
            items={[
              { label: "Session ID", value: session.session_id },
              { label: "Provider", value: session.provider },
              { label: "Case name", value: session.case_name ?? "Not provided" },
              { label: "API key configured", value: session.has_api_key ? "Yes" : "No" },
              { label: "User need", value: session.user_information_needs },
            ]}
          />
        ) : (
          <EmptyState
            title="No session created yet"
            description="Fill in the form above and click Create session to start the framework."
          />
        )}
      </SectionCard>
    </StagePage>
  );
}
