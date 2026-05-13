import re
from pathlib import Path

from app.core.text_utils import derive_contract_id_from_path, slugify
from app.features.execute_onboarding.semantic_transformation.schemas import ClauseArtifact, ContractModelArtifact


CLAUSE_HEADER_LINE_PATTERN = re.compile(
    r"(?im)^\s*(CL(?:A|\u00c1)USULA\s+[^\n]{1,180})\s*$",
)
NUMBERED_SECTION_LINE_PATTERN = re.compile(
    r"(?im)^\s*((?:[1-9]|1[0-9]|2[0-9])\.\s+[A-Z\u00c0-\u00dd][A-Z\u00c0-\u00dd0-9 ,/\-\(\)]{2,180}:?)\s*$",
)
CLAUSE_HEADER_INLINE_PATTERN = re.compile(
    r"(CL(?:A|\u00c1)USULA\s+[A-Z0-9\u00aa\u00baIVXLCDM \-\u2013\u2014]+)",
    flags=re.IGNORECASE,
)


class ContractModelBuilder:
    def build(self, source_path: Path, text: str) -> ContractModelArtifact:
        contract_id = derive_contract_id_from_path(source_path)
        clauses = self._extract_clauses(text)
        metadata = self._build_metadata(source_path, contract_id, clauses)

        return ContractModelArtifact(
            contract_id=contract_id,
            source_path=str(source_path),
            source_name=source_path.name,
            file_type=source_path.suffix.lower().lstrip("."),
            text_length=len(text),
            metadata=metadata,
            clauses=clauses,
            raw_text_preview=text[:500],
        )

    def _extract_clauses(self, text: str) -> list[ClauseArtifact]:
        matches = self._find_clause_headers(text)
        if not matches:
            excerpt = text[:400].strip()
            return [
                ClauseArtifact(
                    clause_id="document_body",
                    title="Document Body",
                    text=text[:5000],
                    evidence_excerpt=excerpt,
                )
            ]

        clauses: list[ClauseArtifact] = []
        for index, match in enumerate(matches):
            start = match.start()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            body = text[start:end].strip()
            title = self._clean_title(match.group(1))
            clauses.append(
                ClauseArtifact(
                    clause_id=slugify(title),
                    title=title,
                    text=body[:8000],
                    evidence_excerpt=body[:280],
                )
            )
        return clauses

    def _build_metadata(
        self,
        source_path: Path,
        contract_id: str,
        clauses: list[ClauseArtifact],
    ) -> dict[str, str | int]:
        match = re.search(r"(\d{3})_(\d{4})", source_path.stem)
        metadata: dict[str, str | int] = {
            "contract_id": contract_id,
            "file_name": source_path.name,
            "extension": source_path.suffix.lower().lstrip("."),
            "clause_count": len(clauses),
        }
        if match:
            metadata["ocs_number"] = match.group(1)
            metadata["contract_year"] = match.group(2)
        return metadata

    def _find_clause_headers(self, text: str) -> list[re.Match[str]]:
        line_matches = list(CLAUSE_HEADER_LINE_PATTERN.finditer(text))
        if len(line_matches) >= 2:
            return line_matches
        numbered_matches = list(NUMBERED_SECTION_LINE_PATTERN.finditer(text))
        if len(numbered_matches) >= 3:
            return numbered_matches
        return list(CLAUSE_HEADER_INLINE_PATTERN.finditer(text))

    def _clean_title(self, title: str) -> str:
        normalized = re.sub(r"\s+", " ", title or "").strip()
        return normalized.rstrip(" .:-")
