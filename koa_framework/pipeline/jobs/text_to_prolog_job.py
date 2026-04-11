"""
TextToPrologJob — extract structured information from text and generate Prolog facts.

Uses an LLM to analyse text documents, extract entities and relations,
and produce Prolog predicates with confidence scores.
"""
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any

from ..job import Job
from ..box import Box

logger = logging.getLogger(__name__)

# ── Constants ────────────────────────────────────────────────────────────

DEFAULT_CONFIDENCE = 0.8
PROGRESS_LOG_INTERVAL = 10

_DEFAULT_PROMPT_TEMPLATE_PATH = (
    Path(__file__).resolve().parents[2]
    / "prompts"
    / "templates"
    / "text_to_prolog_default.txt"
)

DEFAULT_PROMPT_TEMPLATE = """\
Analise o texto abaixo e extraia informações estruturadas em formato Prolog.

TEXTO:
{text}

INSTRUÇÕES:
1. Identifique entidades principais (conceitos, objetos, agentes)
2. Identifique relações entre entidades
3. Gere predicados Prolog com formato: predicado(entidade1, entidade2, confianca).
4. Use snake_case para nomes de predicados e underscores para espaços
5. Confiança deve ser um float entre 0.0 e 1.0
6. Use predicados semânticos como: utiliza, beneficia, analisa, demonstra, etc.

DOMÍNIO: {domain_context}

FORMATO DE SAÍDA:
Retorne APENAS os predicados Prolog, um por linha, sem explicações.
Exemplo:
utiliza('Aprendizado_de_Maquina', 'Redes_Neurais', 0.95).
beneficia('Telemedicina', 'Pacientes_Rurais', 0.90).
analisa('Artigo', 'Impacto_Ambiental', 0.85).

PREDICADOS PROLOG:"""


def _load_prompt_template(
    prompt_template: Optional[str],
    prompt_template_path: Optional[str],
) -> str:
    """Resolve prompt template from explicit text, file path, or default file."""
    if prompt_template:
        return prompt_template

    if prompt_template_path:
        path = Path(prompt_template_path)
        if path.exists():
            return path.read_text(encoding="utf-8")
        logger.warning("Prompt template path not found: %s", prompt_template_path)

    if _DEFAULT_PROMPT_TEMPLATE_PATH.exists():
        return _DEFAULT_PROMPT_TEMPLATE_PATH.read_text(encoding="utf-8")

    return DEFAULT_PROMPT_TEMPLATE


class TextToPrologJob(Job):
    """
    Generic job to extract structured information from text and generate Prolog facts.

    Workflow:
        1. Read text documents from ``box.artifacts``
        2. Use an LLM to extract entities, relations, and facts
        3. Generate Prolog predicates with confidence scores
        4. Store results in ``box.artifacts``

    Box input:
        - documents: ``List[dict]`` with text fields
          (e.g. ``[{'titulo': …, 'abstract': …}]``)
        - llm_provider: LLM provider instance
          (e.g. ``OllamaProvider``, ``GeminiProvider``)

    Box output:
        - prolog_facts:      list of parsed fact dicts
        - prolog_code:       complete Prolog source as a string
        - extraction_stats:  statistics about the extraction run

    Configuration (constructor):
        - text_fields:            fields to combine from each document
        - max_documents:          cap on how many documents to process
        - confidence_threshold:   minimum confidence for a fact (0.0–1.0)
        - domain_context:         extra domain hint passed to the LLM
        - prompt_template:        custom prompt (uses default if ``None``)
    """

    def __init__(
        self,
        text_fields: Optional[List[str]] = None,
        max_documents: Optional[int] = None,
        confidence_threshold: float = 0.7,
        domain_context: str = "",
        prompt_template: Optional[str] = None,
        prompt_template_path: Optional[str] = None,
    ):
        super().__init__()
        self.text_fields = text_fields or ["titulo", "abstract"]
        self.max_documents = max_documents
        self.confidence_threshold = confidence_threshold
        self.domain_context = domain_context
        self.prompt_template = _load_prompt_template(prompt_template, prompt_template_path)

    # ── Validation ────────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        """Return *True* when *documents* and *llm_provider* are present."""
        if "documents" not in box.artifacts:
            logger.warning("documents not found in box.artifacts")
            return False
        if "llm_provider" not in box.artifacts:
            logger.warning("llm_provider not found in box.artifacts")
            return False
        if not box.artifacts["documents"]:
            logger.warning("documents list is empty")
            return False
        return True

    # ── Execution ─────────────────────────────────────────────────────────

    def execute(self, box: Box) -> Box:
        """Extract structured information and generate Prolog facts."""
        documents = box.artifacts["documents"]
        llm_provider = box.artifacts["llm_provider"]

        if self.max_documents:
            documents = documents[: self.max_documents]

        logger.info("Processing %d documents for Prolog extraction", len(documents))

        all_facts: List[Dict[str, Any]] = []
        stats = self._new_stats(len(documents))

        for document_index, document in enumerate(documents):
            self._process_single_document(
                document, document_index, llm_provider, all_facts, stats,
            )
            if (document_index + 1) % PROGRESS_LOG_INTERVAL == 0:
                logger.info(
                    "Processed %d/%d documents", document_index + 1, len(documents),
                )

        prolog_code = _generate_prolog_code(all_facts)

        box.artifacts["prolog_facts"] = all_facts
        box.artifacts["prolog_code"] = prolog_code
        box.artifacts["extraction_stats"] = stats

        _log_extraction_summary(stats)
        return box

    # ── Per-document processing ───────────────────────────────────────────

    def _process_single_document(
        self,
        document: Dict[str, Any],
        document_index: int,
        llm_provider,
        accumulated_facts: List[Dict[str, Any]],
        stats: Dict[str, int],
    ) -> None:
        """Extract Prolog facts from one document and append to *accumulated_facts*."""
        try:
            combined_text = self._combine_text_fields(document)
            if not combined_text:
                logger.debug("Document %d has no text in specified fields", document_index)
                return

            prompt = self.prompt_template.format(
                text=combined_text, domain_context=self.domain_context,
            )
            llm_response = llm_provider.generate(prompt)

            raw_facts = _parse_prolog_facts(llm_response, document)
            confident_facts = [
                fact for fact in raw_facts
                if fact.get("confidence", 0.0) >= self.confidence_threshold
            ]

            accumulated_facts.extend(confident_facts)
            stats["processed"] += 1
            stats["facts_extracted"] += len(raw_facts)
            stats["facts_accepted"] += len(confident_facts)

        except Exception as exc:
            logger.warning("Error processing document %d: %s", document_index, exc)
            stats["errors"] += 1

    def _combine_text_fields(self, document: Dict[str, Any]) -> str:
        """Combine the configured text fields of *document* into a single string."""
        parts: List[str] = []
        for field_name in self.text_fields:
            value = document.get(field_name)
            if value:
                parts.append(f"{field_name.upper()}: {value}")
        return "\n\n".join(parts)

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _new_stats(total_documents: int) -> Dict[str, int]:
        return {
            "total_documents": total_documents,
            "processed": 0,
            "facts_extracted": 0,
            "facts_accepted": 0,
            "errors": 0,
        }


# ── Module-level helpers ─────────────────────────────────────────────────

def _parse_prolog_facts(
    llm_response: str, source_document: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Parse Prolog predicates from a raw LLM response string."""
    facts: List[Dict[str, Any]] = []

    for line in llm_response.strip().splitlines():
        line = line.strip()
        if not line or line.startswith("%") or line.startswith("#"):
            continue

        parsed = _parse_single_predicate(line, source_document)
        if parsed is not None:
            facts.append(parsed)

    return facts


def _parse_single_predicate(
    line: str, source_document: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Try to parse one Prolog predicate line into a fact dict.

    Returns ``None`` when the line cannot be parsed.
    """
    if "(" not in line or ")" not in line:
        return None

    try:
        predicate_name = line[: line.index("(")].strip()
        arguments_part = line[line.index("(") + 1 : line.rindex(")")].strip()
        arguments = [arg.strip().strip("'\"") for arg in arguments_part.split(",")]

        if len(arguments) < 2:
            return None

        confidence, entities = _extract_confidence_and_entities(arguments)

        return {
            "predicate": predicate_name,
            "entities": entities,
            "confidence": confidence,
            "source": source_document.get("titulo", "unknown"),
            "raw": line,
        }
    except Exception as exc:
        logger.debug("Failed to parse line: %s — %s", line, exc)
        return None


def _extract_confidence_and_entities(
    arguments: List[str],
) -> tuple:
    """Separate the trailing confidence float from entity arguments.

    Returns ``(confidence, entity_list)``.
    """
    try:
        confidence = float(arguments[-1])
        entities = arguments[:-1]
    except ValueError:
        confidence = DEFAULT_CONFIDENCE
        entities = arguments
    return confidence, entities


def _generate_prolog_code(facts: List[Dict[str, Any]]) -> str:
    """Generate complete Prolog source code from a list of fact dicts."""
    header_lines = [
        "% Prolog facts extracted from text using LLM",
        "% Generated by TextToPrologJob",
        "%",
        "",
    ]

    facts_by_predicate: Dict[str, List[Dict[str, Any]]] = {}
    for fact in facts:
        facts_by_predicate.setdefault(fact["predicate"], []).append(fact)

    body_lines: List[str] = []
    for predicate_name in sorted(facts_by_predicate):
        body_lines.append(f"% Predicate: {predicate_name}")
        body_lines.append("")
        for fact in facts_by_predicate[predicate_name]:
            body_lines.append(_format_prolog_fact(predicate_name, fact))
        body_lines.append("")

    return "\n".join(header_lines + body_lines)


def _format_prolog_fact(predicate_name: str, fact: Dict[str, Any]) -> str:
    """Format a single fact dict as a Prolog clause string."""
    entities_str = ", ".join(
        f"'{entity}'" if " " in entity else entity
        for entity in fact["entities"]
    )
    confidence = fact["confidence"]
    return f"{predicate_name}({entities_str}, {confidence:.2f})."


def _log_extraction_summary(stats: Dict[str, int]) -> None:
    """Log a human-readable summary of the extraction run."""
    accepted = stats["facts_accepted"]
    extracted = stats["facts_extracted"]
    filtered_out = extracted - accepted
    logger.info(
        "Extraction complete: %d facts from %d documents", accepted, stats["processed"],
    )
    if filtered_out > 0:
        logger.info("Filtered out %d low-confidence facts", filtered_out)
