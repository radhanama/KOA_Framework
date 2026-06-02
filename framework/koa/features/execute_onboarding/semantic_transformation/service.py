import re
from pathlib import Path

from koa.features.execute_onboarding.semantic_transformation.contract_model_builder import ContractModelBuilder
from koa.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from koa.features.multiple_data_sources.data_source_adapters.txt_source import TxtSourceAdapter


class SemanticTransformationService:
    def __init__(self) -> None:
        self.txt_reader = TxtSourceAdapter()
        self.builder = ContractModelBuilder()
        self._pdf_reader = None  # lazy — pypdf only loaded on first PDF read

    def read_text(self, source_path: Path) -> str:
        suffix = source_path.suffix.lower()
        if suffix == ".txt":
            return self._normalize_extracted_text(self.txt_reader.read_text(source_path))
        if suffix == ".pdf":
            if self._pdf_reader is None:
                from koa.features.multiple_data_sources.data_source_adapters.pdf_source import PdfSourceAdapter
                self._pdf_reader = PdfSourceAdapter()
            return self._normalize_extracted_text(self._pdf_reader.read_text(source_path))
        raise ValueError(f"Unsupported source file: {source_path}")

    def transform_from_text(self, source_path: Path, text: str) -> ContractModelArtifact:
        return self.builder.build(source_path=source_path, text=text)

    def transform(self, source_path: Path) -> ContractModelArtifact:
        text = self.read_text(source_path)
        return self.transform_from_text(source_path=source_path, text=text)

    def _normalize_extracted_text(self, text: str) -> str:
        normalized = (text or "").replace("\ufeff", "")
        normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
        normalized = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", normalized)
        normalized = normalized.replace("–", "-").replace("—", "-")
        normalized = normalized.replace("“", '"').replace("”", '"')
        normalized = normalized.replace("’", "'")

        cleaned_lines: list[str] = []
        for raw_line in normalized.split("\n"):
            line = re.sub(r"\s+", " ", raw_line).strip()
            if not line:
                cleaned_lines.append("")
                continue
            upper_line = line.upper()
            if (
                upper_line.startswith("CLASSIFICACAO:")
                or upper_line.startswith("CLASSIFICAÇÃO:")
                or upper_line.startswith("PRAZO DA RESTRICAO:")
                or upper_line.startswith("PRAZO DA RESTRIÇÃO:")
                or upper_line.startswith("RESTRICAO DE ACESSO:")
                or upper_line.startswith("RESTRIÇÃO DE ACESSO:")
                or upper_line.startswith("UNIDADE GESTORA:")
                or upper_line.startswith("ELABORADO POR:")
                or upper_line.startswith("REVISADO POR:")
            ):
                continue
            if re.fullmatch(r"[\dIVXLCDM]+", upper_line):
                continue
            if len(re.sub(r"[\W_]+", "", line)) <= 1:
                continue
            cleaned_lines.append(line)

        normalized = "\n".join(cleaned_lines)
        normalized = re.sub(r"\n{3,}", "\n\n", normalized)
        normalized = self._trim_annexes_from_main_body(normalized)
        return normalized.strip()

    def _trim_annexes_from_main_body(self, text: str) -> str:
        annex_match = re.search(r"(?im)^\s*ANEXO\s+[IVXLCDM0-9]+\b", text)
        if not annex_match:
            return text
        clause_count_before_annex = len(
            re.findall(r"(?im)^\s*CL(?:A|\u00c1)USULA\s+[^\n]{1,180}\s*$", text[: annex_match.start()])
        )
        if clause_count_before_annex < 8:
            return text
        return text[: annex_match.start()].rstrip()
