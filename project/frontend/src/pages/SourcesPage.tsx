import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";

import { listSourceFiles, listSources, registerSource, selectSource } from "../lib/api";
import type { SourceFileItem, SourceRecord } from "../lib/schemas";
import { EmptyState, KeyValueGrid, SectionCard, StagePage, StatusBanner } from "../ui/components";

interface SourcesPageProps {
  onSelectionUpdated: (source: SourceRecord | null) => void;
}

export function SourcesPage(props: SourcesPageProps) {
  const [sources, setSources] = useState<SourceRecord[]>([]);
  const [activeSourceId, setActiveSourceId] = useState<string>("");
  const [sourceFiles, setSourceFiles] = useState<SourceFileItem[]>([]);
  const [selectedPaths, setSelectedPaths] = useState<string[]>([]);
  const [customName, setCustomName] = useState("Local v0 source");
  const [customPath, setCustomPath] = useState("");
  const [status, setStatus] = useState("Loading registered sources...");

  const selectedSource = useMemo(
    () => sources.find((source) => source.is_selected) ?? null,
    [sources],
  );

  useEffect(() => {
    void refreshSources();
  }, []);

  useEffect(() => {
    props.onSelectionUpdated(selectedSource);
  }, [props, selectedSource]);

  async function refreshSources() {
    try {
      const items = await listSources();
      setSources(items);
      const initialSource = items.find((source) => source.is_selected) ?? items[0];
      if (initialSource) {
        setActiveSourceId(initialSource.source_id);
        setSelectedPaths(initialSource.selected_file_paths);
      }
      setStatus("Sources loaded successfully.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not load the sources.");
    }
  }

  async function handleLoadFiles() {
    if (!activeSourceId) {
      return;
    }

    setStatus("Reading the files available in the selected source...");
    try {
      const files = await listSourceFiles(activeSourceId);
      setSourceFiles(files);
      const current = sources.find((source) => source.source_id === activeSourceId);
      setSelectedPaths(current?.selected_file_paths ?? []);
      setStatus(`${files.length} file(s) found for this source.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not load the files.");
    }
  }

  async function handleRegisterSource(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setStatus("Registering a new local source...");
    try {
      await registerSource({
        name: customName,
        path: customPath,
        source_kind: "directory",
      });
      await refreshSources();
      setStatus("Source registered successfully.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not register the source.");
    }
  }

  async function handleSelectSource() {
    if (!activeSourceId) {
      return;
    }

    setStatus("Saving the current file selection...");
    try {
      const response = await selectSource({
        source_id: activeSourceId,
        selected_file_paths: selectedPaths,
      });
      await refreshSources();
      props.onSelectionUpdated(response.source);
      setStatus("Selection saved successfully.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not save the selection.");
    }
  }

  function toggleFile(path: string) {
    setSelectedPaths((current) =>
      current.includes(path) ? current.filter((item) => item !== path) : [...current, path],
    );
  }

  return (
    <StagePage
      eyebrow="Phase 2 · multiple_data_sources"
      title="Choose the contracts and prepare onboarding"
      description="In this stage you connect the pipeline to the contract folder and choose the files that will serve as the basis for the rest of the framework. For a straightforward test, prefer the real TXT files from the BNDES v0 flow."
    >
      <div className="page-grid two-col">
        <SectionCard
          title="Active source and selection"
          subtitle="Load the files, choose what enters the case, and persist the selection."
        >
          <div className="form-grid">
            <label className="field">
              <span className="field-label">Registered source</span>
              <select
                value={activeSourceId}
                onChange={(event) => setActiveSourceId(event.target.value)}
                className="select"
              >
                {sources.map((source) => (
                  <option key={source.source_id} value={source.source_id}>
                    {source.name} · {source.path}
                  </option>
                ))}
              </select>
            </label>
            <div className="button-row">
              <button className="button-primary" type="button" onClick={handleLoadFiles}>
                Load files
              </button>
              <button className="button-secondary" type="button" onClick={handleSelectSource}>
                Save selection
              </button>
              <button className="button-ghost" type="button" onClick={refreshSources}>
                Refresh sources
              </button>
            </div>
          </div>
          {selectedSource ? (
            <KeyValueGrid
              items={[
                { label: "Active source", value: selectedSource.name },
                { label: "Path", value: selectedSource.path },
                { label: "Selected files", value: selectedSource.selected_file_paths.length },
              ]}
            />
          ) : (
            <EmptyState
              title="No source selected"
              description="Choose a registered source or register a new folder before continuing."
            />
          )}
        </SectionCard>

        <SectionCard
          title="Register a new local source"
          subtitle="Use this form if you want to point manually to another folder with contracts."
        >
          <form className="form-grid" onSubmit={handleRegisterSource}>
            <label className="field">
              <span className="field-label">Source name</span>
              <input
                value={customName}
                onChange={(event) => setCustomName(event.target.value)}
                className="input"
                placeholder="Example: BNDES v0 contracts"
              />
            </label>
            <label className="field">
              <span className="field-label">Absolute path</span>
              <input
                value={customPath}
                onChange={(event) => setCustomPath(event.target.value)}
                className="input"
                placeholder="Path to a TXT/PDF contracts folder"
              />
            </label>
            <div className="button-row">
              <button className="button-primary" type="submit">
                Register source
              </button>
            </div>
          </form>
        </SectionCard>
      </div>

      <SectionCard
        title="Available files"
        subtitle="Select the contracts that will become part of the current case. For the BNDES demo, a strong combination is TGV + Soluti + G4F."
      >
        {sourceFiles.length === 0 ? (
          <EmptyState
            title="No files loaded"
            description="Click Load files to inspect the TXT and PDF files available in the active source."
          />
        ) : (
          <div className="checkbox-list">
            {sourceFiles.map((file) => (
              <label key={file.file_id} className="checkbox-card">
                <input
                  type="checkbox"
                  checked={selectedPaths.includes(file.path)}
                  onChange={() => toggleFile(file.path)}
                />
                <div className="key-value">
                  <div className="key-value-row">
                    <span className="key-value-label">File</span>
                    <span className="key-value-value">{file.name}</span>
                  </div>
                  <div className="pill-row">
                    <span className="pill">{file.extension.toUpperCase()}</span>
                    <span className="pill">{file.size_bytes} bytes</span>
                  </div>
                </div>
              </label>
            ))}
          </div>
        )}
        <StatusBanner>{status}</StatusBanner>
      </SectionCard>
    </StagePage>
  );
}
