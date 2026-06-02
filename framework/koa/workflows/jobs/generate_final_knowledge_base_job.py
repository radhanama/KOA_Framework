from __future__ import annotations

from pathlib import Path
from typing import Any

from app.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class GenerateFinalKnowledgeBaseJob(PipelineJob):
    """Compose a final Prolog KB from semantic ground (+ optional extra files)."""

    JOB_METADATA = JobMetadata(
        slug="generate_final_knowledge_base",
        label="Final knowledge base",
        summary="Compose the final Prolog KB from semantic ground and optional extras.",
        role="formal",
    )

    def __init__(self) -> None:
        super().__init__("generate_final_knowledge_base")

    def validate(self, box: PipelineBox) -> bool:
        semantic_ground = box.get_artifact("generate_semantic_ground.response")
        semantic_ground_path = getattr(semantic_ground, "semantic_ground_prolog_path", None)
        return bool(semantic_ground_path)

    def execute(self, box: PipelineBox) -> PipelineBox:
        semantic_ground = box.get_artifact("generate_semantic_ground.response")
        semantic_ground_path = Path(str(getattr(semantic_ground, "semantic_ground_prolog_path", "")))
        if not semantic_ground_path.exists():
            raise FileNotFoundError(
                f"Semantic ground Prolog not found: {semantic_ground_path}"
            )

        run_dir = box.require_run_directory()
        filename = str(box.metadata.get("final_kb_filename") or "KOA_academic_kb.pl")
        final_kb_path = run_dir / filename

        header_lines_raw = box.metadata.get("final_kb_header_lines")
        header_lines = (
            [str(item) for item in header_lines_raw]
            if isinstance(header_lines_raw, list)
            else []
        )

        sources = [("semantic_ground", semantic_ground_path), *self._parse_extra_sources(box)]
        self._concat_prolog_files(final_kb_path, sources, header_lines=header_lines)

        total_lines = sum(
            1 for _ in final_kb_path.open("r", encoding="utf-8", errors="ignore")
        )
        size_kb = final_kb_path.stat().st_size / 1024
        result = {
            "final_kb": str(final_kb_path),
            "total_lines": total_lines,
            "size_kb": size_kb,
            "sources": [str(path) for _, path in sources if path.exists()],
        }

        box.set_artifact("generate_final_knowledge_base.result", result)
        box.set_artifact("generate_final_knowledge_base.final_kb", str(final_kb_path))
        box.set_artifact("generate_final_knowledge_base.sources", result["sources"])

        return box

    @staticmethod
    def _parse_extra_sources(box: PipelineBox) -> list[tuple[str, Path]]:
        raw = box.metadata.get("extra_prolog_files")
        if not isinstance(raw, list):
            return []

        parsed: list[tuple[str, Path]] = []
        for item in raw:
            label: str | None = None
            path_raw: Any = None
            if isinstance(item, dict):
                label = str(item.get("label", "")).strip() or None
                path_raw = item.get("path")
            elif isinstance(item, (list, tuple)) and len(item) == 2:
                label = str(item[0]).strip() or None
                path_raw = item[1]

            if not path_raw:
                continue

            path = Path(str(path_raw))
            if not path.exists():
                continue
            parsed.append((label or path.stem, path))

        return parsed

    @staticmethod
    def _concat_prolog_files(
        target: Path,
        sources: list[tuple[str, Path]],
        *,
        header_lines: list[str] | None = None,
    ) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)

        lines: list[str] = []
        if header_lines:
            lines.extend(header_lines)
            lines.append("")

        for label, source in sources:
            if not source.exists():
                continue
            lines.append(f"% ===== {label} ({source.name}) =====")
            lines.append(source.read_text(encoding="utf-8", errors="ignore").strip())
            lines.append("")

        target.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
