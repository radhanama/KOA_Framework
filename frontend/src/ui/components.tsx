import type { PropsWithChildren, ReactNode } from "react";

type StatusTone = "neutral" | "success" | "warning" | "danger";

export function StagePage(props: {
  eyebrow: string;
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <main className="page">
      <header className="page-header">
        <p className="page-eyebrow">{props.eyebrow}</p>
        <h1 className="page-title">{props.title}</h1>
        <p className="page-description">{props.description}</p>
      </header>
      <div className="page-grid">{props.children}</div>
    </main>
  );
}

export function SectionCard(
  props: PropsWithChildren<{
    title: string;
    subtitle?: string;
    actions?: ReactNode;
  }>,
) {
  return (
    <section className="card">
      <header className="card-header">
        <h2 className="card-title">{props.title}</h2>
        {props.subtitle ? <p className="card-subtitle">{props.subtitle}</p> : null}
      </header>
      {props.actions}
      {props.children}
    </section>
  );
}

export function StatusBanner(props: { tone?: StatusTone; children: ReactNode }) {
  return (
    <div className={`status-banner is-${props.tone ?? "neutral"}`}>{props.children}</div>
  );
}

export function EmptyState(props: { title: string; description: string }) {
  return (
    <div className="empty-state">
      <strong>{props.title}</strong>
      <div>{props.description}</div>
    </div>
  );
}

export function KeyValueGrid(props: { items: Array<{ label: string; value: ReactNode }> }) {
  return (
    <div className="key-value">
      {props.items.map((item) => (
        <div className="key-value-row" key={item.label}>
          <span className="key-value-label">{item.label}</span>
          <span className="key-value-value">{item.value}</span>
        </div>
      ))}
    </div>
  );
}

export function Pill(props: { tone?: "success" | "warning" | "danger"; children: ReactNode }) {
  const toneClass = props.tone ? ` ${props.tone}` : "";
  return <span className={`pill${toneClass}`}>{props.children}</span>;
}
