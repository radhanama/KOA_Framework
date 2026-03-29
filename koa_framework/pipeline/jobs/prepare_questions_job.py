"""Prepare competency questions text file from records for KOA SemanticUnpackingJob.

All domain-specific data comes from the Box:
    - artifacts['competency_questions']:       list of question strings (REQUIRED)
    - artifacts['max_abstract_chars']:          max chars per abstract (default 2000)
    - artifacts['competency_header_title']:     header title text (default: 'COMPETENCY QUESTIONS')
    - artifacts['requirements_filename']:       output filename (default: 'requirements.txt')
    - artifacts['requirements_section_labels']: dict with section/field labels (optional)

The instance/application is responsible for providing competency_questions and labels.
"""

import logging
from pathlib import Path
from typing import Dict, List, Any

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box

logger = logging.getLogger(__name__)

# Framework defaults (generic, not domain-specific)
_DEFAULT_MAX_ABSTRACT_CHARS = 2000
_DEFAULT_HEADER_TITLE = "COMPETENCY QUESTIONS"
_DEFAULT_REQUIREMENTS_FILENAME = "requirements.txt"
_DEFAULT_SECTION_LABELS = {
    "questions_section": "COMPETENCY QUESTIONS:",
    "records_section": "DOCUMENT ABSTRACTS:",
    "record_prefix": "Document",
    "field_title": "Title",
    "field_year": "Year",
    "field_authors": "Authors",
    "field_abstract": "Abstract",
}


class PrepareCompetencyQuestionsJob(Job):
    """Write a competency-questions text file from records.

    Domain-specific configuration MUST be provided by the instance via the Box:

    - ``artifacts['competency_questions']``      — list of question strings (REQUIRED)
    - ``artifacts['max_abstract_chars']``         — max chars per abstract (optional)
    - ``artifacts['competency_header_title']``    — header title (optional)
    - ``artifacts['requirements_filename']``      — output filename (optional)

    Box input:
        - artifacts['records']: list of dicts with uid/titulo/abstract/ano/autores
        - artifacts['competency_questions']: list of question strings

    Box output:
        - competency_questions_file: path to the generated requirements file
    """

    def validate(self, box: Box) -> bool:
        has_records = bool(box.artifacts.get("records"))
        has_questions = bool(box.artifacts.get("competency_questions"))
        if has_records and not has_questions:
            logger.warning(
                "PrepareCompetencyQuestionsJob: 'competency_questions' not provided in Box. "
                "This job requires instance-specific questions to be injected."
            )
        return has_records and has_questions

    def execute(self, box: Box) -> Box:
        records = box.artifacts["records"]
        output_dir = Path(box.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Read domain-specific data from Box (questions are required, others optional)
        questions = box.artifacts["competency_questions"]
        max_chars = box.artifacts.get("max_abstract_chars", _DEFAULT_MAX_ABSTRACT_CHARS)
        header_title = box.artifacts.get("competency_header_title", _DEFAULT_HEADER_TITLE)
        filename = box.artifacts.get("requirements_filename", _DEFAULT_REQUIREMENTS_FILENAME)
        labels = box.artifacts.get("requirements_section_labels", _DEFAULT_SECTION_LABELS)

        requirements_file = output_dir / filename
        requirements_text = self._build_requirements_document(records, questions, max_chars, header_title, labels)
        requirements_file.write_text(requirements_text, encoding="utf-8")

        box.competency_questions_file = str(requirements_file)
        logger.info(f"  📄 Competency questions: {requirements_file.name} ({len(requirements_text):,} chars)")
        return box

    # ── Document building ────────────────────────────────────────────────

    @staticmethod
    def _build_requirements_document(
        records: List[Dict[str, Any]],
        questions: List[str],
        max_chars: int,
        header_title: str,
        labels: Dict[str, str],
    ) -> str:
        """Build the full requirements document with questions + abstracts."""
        header = _build_header_section(questions, header_title, labels)
        abstracts = _build_abstracts_section(records, max_chars, labels)
        return header + abstracts


def _build_header_section(questions: List[str], header_title: str, labels: Dict[str, str]) -> str:
    """Build the header with competency questions."""
    lines = [
        f"{header_title}\n",
        f"{labels['questions_section']}\n",
    ]
    lines.extend(questions)
    lines.append(f"\n\n{labels['records_section']}\n")
    return "\n".join(lines)


def _build_abstracts_section(records: List[Dict[str, Any]], max_chars: int, labels: Dict[str, str]) -> str:
    """Build the abstracts section from all records."""
    lines = []
    for record in records:
        lines.append(f"\n--- {labels['record_prefix']}: {record['uid']} ---")
        lines.append(f"{labels['field_title']}: {record['titulo']}")
        lines.append(f"{labels['field_year']}: {record['ano']}")
        lines.append(f"{labels['field_authors']}: {', '.join(record['autores'])}")
        lines.append(f"{labels['field_abstract']}: {record['abstract'][:max_chars]}")
        lines.append("")
    return "\n".join(lines)
