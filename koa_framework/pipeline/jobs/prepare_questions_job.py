"""Prepare competency questions text file from records for KOA SemanticUnpackingJob.

All domain-specific data comes from the Box:
    - artifacts['competency_questions']:       list of question strings
    - artifacts['max_abstract_chars']:          max chars per abstract (default 2000)
    - artifacts['competency_header_title']:     header title text

If not present in the Box, sensible defaults are used.
"""

import logging
from pathlib import Path
from typing import Dict, List, Any

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box

logger = logging.getLogger(__name__)

# Defaults — used only when the Box does not provide overrides
_DEFAULT_MAX_ABSTRACT_CHARS = 2000

_DEFAULT_COMPETENCY_QUESTIONS = [ #TODO: Refinar coerencia das perguntas.
    "1. Quem dos professores é especialistas em Machine Learning?",
    "2. Quem dos professores tratam de processamento de linguagem natural?",
    "3. Quem trabalha com inteligência artificial aplicada à saúde?",
    "4. Quem são os principais métodos de pesquisa usados na área de redes?",
    "5. Quem conceitos são mais frequentes nas professores de visão computacional?",
    "6. Quem dos professores utilizam deep learning?",
    "7. Quem pesquisa sobre engenharia de software e métodos ágeis?",
    "8. Quem são as áreas de aplicação mais comuns na ciência da computação?",
    "9. Quem dos professores colaboram em tópicos de segurança da informação?",
    "10. Quem dos professores combinam conceitos de banco de dados e big data?",
]
## TODO: Quais são as competecias da puc rio. Ex: competencia aero espacial não tem ninguem

_DEFAULT_HEADER_TITLE = "NECESSIDADES DE INFORMAÇÃO — PESQUISA ACADÊMICA"


class PrepareCompetencyQuestionsJob(Job):
    """Write a competency-questions text file from records.

    Domain-specific configuration is read from the Box at runtime:

    - ``artifacts['competency_questions']``      — list of question strings
    - ``artifacts['max_abstract_chars']``         — max chars per abstract
    - ``artifacts['competency_header_title']``    — header title

    If not provided, defaults are used for backward compatibility.

    Box input:
        - artifacts['records']: list of dicts with uid/titulo/abstract/ano/autores

    Box output:
        - competency_questions_file: path to the generated .txt
    """

    def validate(self, box: Box) -> bool:
        return bool(box.artifacts.get("records"))

    def execute(self, box: Box) -> Box:
        records = box.artifacts["records"]
        output_dir = Path(box.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Read domain-specific data from Box (fall back to defaults)
        questions = box.artifacts.get("competency_questions", _DEFAULT_COMPETENCY_QUESTIONS)
        max_chars = box.artifacts.get("max_abstract_chars", _DEFAULT_MAX_ABSTRACT_CHARS)
        header_title = box.artifacts.get("competency_header_title", _DEFAULT_HEADER_TITLE)

        requirements_file = output_dir / "academic_requirements.txt"
        requirements_text = self._build_requirements_document(records, questions, max_chars, header_title)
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
    ) -> str:
        """Build the full requirements document with questions + abstracts."""
        header = _build_header_section(questions, header_title)
        abstracts = _build_abstracts_section(records, max_chars)
        return header + abstracts


def _build_header_section(questions: List[str], header_title: str) -> str:
    """Build the header with competency questions."""
    lines = [
        f"{header_title}\n",
        "PERGUNTAS DE COMPETÊNCIA:\n",
    ]
    lines.extend(questions)
    lines.append("\n\nABSTRACTS DAS PRODUÇÕES:\n")
    return "\n".join(lines)


def _build_abstracts_section(records: List[Dict[str, Any]], max_chars: int) -> str:
    """Build the abstracts section from all records."""
    lines = []
    for record in records:
        lines.append(f"\n--- Produção: {record['uid']} ---")
        lines.append(f"Título: {record['titulo']}")
        lines.append(f"Ano: {record['ano']}")
        lines.append(f"Autores: {', '.join(record['autores'])}")
        lines.append(f"Abstract: {record['abstract'][:max_chars]}")
        lines.append("")
    return "\n".join(lines)
