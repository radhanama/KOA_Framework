import { ProviderId, ProviderOption } from "../../lib/schemas";
import { SectionCard } from "../../ui/components";

interface LlmSettingsFormProps {
  providers: ProviderOption[];
  provider: ProviderId;
  apiKey: string;
  caseName: string;
  onProviderChange: (value: ProviderId) => void;
  onApiKeyChange: (value: string) => void;
  onCaseNameChange: (value: string) => void;
}

export function LlmSettingsForm(props: LlmSettingsFormProps) {
  return (
    <SectionCard
      title="Session settings"
      subtitle="Choose the structural provider, add an API key if you want, and give the case a recognizable name."
    >
      <label className="field">
        <span className="field-label">LLM provider</span>
        <select
          value={props.provider}
          onChange={(event) => props.onProviderChange(event.target.value as ProviderId)}
          className="select"
        >
          {props.providers.map((provider) => (
            <option key={provider.id} value={provider.id}>
              {provider.label}
            </option>
          ))}
        </select>
      </label>

      <label className="field">
        <span className="field-label">API key</span>
        <input
          type="password"
          value={props.apiKey}
          onChange={(event) => props.onApiKeyChange(event.target.value)}
          placeholder="Optional in this structural version"
          className="input"
        />
      </label>

      <label className="field">
        <span className="field-label">Case name</span>
        <input
          type="text"
          value={props.caseName}
          onChange={(event) => props.onCaseNameChange(event.target.value)}
          placeholder="Example: End-to-end BNDES validation"
          className="input"
        />
      </label>
    </SectionCard>
  );
}
