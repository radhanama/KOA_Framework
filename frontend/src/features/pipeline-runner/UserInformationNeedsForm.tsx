import { SectionCard } from "../../ui/components";

interface UserInformationNeedsFormProps {
  value: string;
  onChange: (value: string) => void;
}

export function UserInformationNeedsForm(props: UserInformationNeedsFormProps) {
  return (
    <SectionCard
      title="Information needs"
      subtitle="Describe the user context, the risks of interest, and the questions that should guide the rest of the framework."
    >
      <textarea
        value={props.value}
        onChange={(event) => props.onChange(event.target.value)}
        placeholder="Paste the contents of KOA_user_information_needs_gseg.txt here or describe the case need manually."
        rows={12}
        className="textarea"
      />
    </SectionCard>
  );
}
