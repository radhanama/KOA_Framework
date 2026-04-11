"""Generic Ontology Grounding Job.

Job genérico que funciona com QUALQUER ontologia (VIVO, CSO, UFO, ENVO, etc.):
1. Auto-analisa a ontologia (lê OWL/CSV/Prolog, extrai estrutura)
2. Usa LLM para gerar um prompt de grounding específico para essa ontologia
3. Armazena o prompt gerado em cache (SQLite por padrão) para reutilização
4. Usa o prompt (gerado ou cacheado) para groundar os modelos Prolog guided

Cada ontologia vira uma instância separada deste job na pipeline.

Exemplo de uso::

    from koa_framework.pipeline.jobs import GenericOntologyGroundingJob

    grounding_ufo = GenericOntologyGroundingJob(
        llm_model=llm,
        ontology_name="UFO",
        ontology_source="data/modelos/UFO_Service_Contract_Ontology_v2.pl",
        domain_hint="legal contracts",
    )
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.pipeline.ontology_analyzer import OntologyAnalyzer
from koa_framework.pipeline.prompt_cache import PromptCache, SqlitePromptCache
from koa_framework.prompts.prompt_manager import PromptManager
from koa_framework.llm.utils import call_llm_with_retry, strip_markdown_fences

logger = logging.getLogger(__name__)

_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "prompts" / "templates"
_prompt_manager = PromptManager(_TEMPLATES_DIR)


class GenericOntologyGroundingJob(Job):
    """Ground guided Prolog models using ANY ontology.

    Flow:
    1. Compute ontology hash
    2. Check cache for an existing prompt (same hash)
    3. If no cache:
       a. Analyze the ontology automatically (``OntologyAnalyzer``)
       b. Generate a grounding prompt via LLM
       c. Save the prompt to cache
    4. Use the prompt to ground each guided model via LLM
    5. Produce grounded ``.pl`` files + a merged file

    Box input:
        - ``artifacts['guided_completed']``: True
        - ``artifacts['guided_models']``: list of ``.pl`` file paths
        - ``artifacts['records']``: list of metadata dicts (optional)
        - ``output_dir``: output directory

    Box output (keys prefixed with ``{ontology_name_lower}_``):
        - ``{name}_grounding_results``: list of result dicts
        - ``{name}_grounded_models``: list of grounded ``.pl`` paths
        - ``{name}_grounding_file``: path to the merged file
        - ``{name}_grounding_completed``: True
    """

    def __init__(
        self,
        *,
        ontology_name: str,
        ontology_source: str,
    ):
        """Initialize GenericOntologyGroundingJob.
        
        Configuration (read from Box at runtime):
            - box.llm_model: LLM instance (REQUIRED)
            - box.artifacts['domain_hint']: domain description (default "")
            - box.artifacts['sleep_between']: pause between calls (default 0.5)
            - box.artifacts['retry_max']: max retries (default 3)
            - box.artifacts['retry_backoff']: backoff seconds (default 10.0)
            - box.artifacts['resume']: skip processed models (default True)
            - box.artifacts['prompt_cache']: PromptCache instance (default SqlitePromptCache)
        
        Args:
            ontology_name: short name (e.g. "UFO", "VIVO", "CSO")
            ontology_source: path to ontology file (.owl, .csv, .pl)
        """
        self.ontology_name = ontology_name.upper()
        self.ontology_source = Path(ontology_source)

        # Lazy-initialised
        self._grounding_prompt: Optional[str] = None
        self._analyzer: Optional[OntologyAnalyzer] = None

    # ── Job interface ────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        # Check LLM model
        if not hasattr(box, 'llm_model') or box.llm_model is None:
            logger.error(f"GenericOntologyGroundingJob[{self.ontology_name}]: box.llm_model is required")
            return False
        
        if not box.artifacts.get("guided_completed"):
            logger.warning(
                f"GenericOntologyGroundingJob[{self.ontology_name}]: "
                f"guided onboarding not completed"
            )
            return False
        if not box.artifacts.get("guided_models"):
            logger.warning(
                f"GenericOntologyGroundingJob[{self.ontology_name}]: "
                f"no guided models"
            )
            return False
        if not self.ontology_source.exists():
            logger.warning(
                f"GenericOntologyGroundingJob[{self.ontology_name}]: "
                f"file not found: {self.ontology_source}"
            )
            return False
        return True

    def execute(self, box: Box) -> Box:
        name_lower = self.ontology_name.lower()
        logger.info(f"=== Ontology Grounding: {self.ontology_name} ===")

        # Read config from Box
        domain_hint = box.artifacts.get("domain_hint", "")
        sleep_between = box.artifacts.get("sleep_between", 0.5)
        retry_max = box.artifacts.get("retry_max", 3)
        retry_backoff = box.artifacts.get("retry_backoff", 10.0)
        resume = box.artifacts.get("resume", True)
        prompt_cache = box.artifacts.get("prompt_cache")

        # Ensure we have a cache backend
        if prompt_cache is None:
            cache_dir = Path(box.output_dir) if box.output_dir else Path.cwd()
            prompt_cache = SqlitePromptCache(
                db_path=cache_dir / "koa_prompt_cache.db",
            )

        # ── Step 1: get or generate grounding prompt ──
        grounding_prompt_template = self._get_or_generate_prompt(
            box=box,
            prompt_cache=prompt_cache,
            domain_hint=domain_hint,
            retry_max=retry_max,
            retry_backoff=retry_backoff,
        )
        if not grounding_prompt_template:
            logger.error(
                f"❌ Could not obtain grounding prompt for {self.ontology_name}"
            )
            box.artifacts[f"{name_lower}_grounding_completed"] = False
            return box

        # ── Step 2: ground each guided model ──
        guided_models = box.artifacts.get("guided_models", [])
        records = box.artifacts.get("records", [])
        records_by_uid = {str(r.get("uid")): r for r in records}

        output_dir = Path(box.output_dir)
        stage_dir = output_dir / f"{name_lower}_grounding"
        stage_dir.mkdir(parents=True, exist_ok=True)

        results: List[Dict[str, Any]] = []
        for index, model_path_str in enumerate(guided_models):
            model_path = Path(model_path_str)
            uid = model_path.stem.replace("KOA_", "")
            output_file = stage_dir / f"KOA_{self.ontology_name}_{uid}.pl"

            if resume and output_file.exists() and output_file.stat().st_size > 10:
                logger.info(f"  ♻️  Resume: {output_file.name}")
                results.append(
                    {"uid": uid, "output_file": str(output_file), "resumed": True}
                )
                continue

            model_text = model_path.read_text(encoding="utf-8")
            rec = records_by_uid.get(uid, {})

            prompt = self._build_model_prompt(
                grounding_prompt_template, uid, rec, model_text,
            )

            label = f"G-{self.ontology_name}-{index + 1}"
            try:
                grounded = call_llm_with_retry(
                    box.llm_model, prompt, label,
                    retry_max, retry_backoff,
                )
                grounded = strip_markdown_fences(grounded).strip()
                if not grounded:
                    raise ValueError("LLM returned empty grounding")

                output_file.write_text(grounded + "\n", encoding="utf-8")
                logger.info(f"  ✅ {output_file.name} ({len(grounded)} chars)")
                results.append(
                    {"uid": uid, "output_file": str(output_file), "size": len(grounded)}
                )
            except Exception as exc:
                logger.error(f"  ❌ Grounding failed for {uid}: {exc}")
                results.append({"uid": uid, "error": str(exc)})

            if index < len(guided_models) - 1:
                time.sleep(sleep_between)

        # ── Step 3: merge ──
        merged_file = output_dir / f"KOA_all_{name_lower}_grounded.pl"
        merged_count = self._write_merged_file(results, merged_file)

        grounded_models = [
            r["output_file"] for r in results if "error" not in r
        ]
        box.artifacts[f"{name_lower}_grounding_results"] = results
        box.artifacts[f"{name_lower}_grounded_models"] = grounded_models
        box.artifacts[f"{name_lower}_grounding_file"] = str(merged_file)
        box.artifacts[f"{name_lower}_grounding_completed"] = True
        existing_grounded = list(box.artifacts.get("grounded_models", []))
        merged_grounded: List[str] = []
        for path in existing_grounded + grounded_models:
            if path and path not in merged_grounded:
                merged_grounded.append(path)
        box.artifacts["grounded_models"] = merged_grounded

        logger.info(
            f"✅ Grounding {self.ontology_name} complete: "
            f"{merged_count} models merged"
        )
        return box

    # ── Prompt generation pipeline ───────────────────────────────────────

    def _get_or_generate_prompt(
        self,
        *,
        box: Box,
        prompt_cache: PromptCache | None,
        domain_hint: str,
        retry_max: int,
        retry_backoff: float,
    ) -> Optional[str]:
        """Get cached prompt or generate a new one via LLM."""
        if self._grounding_prompt:
            return self._grounding_prompt

        ontology_hash = self._compute_ontology_hash()

        # Try cache
        if prompt_cache:
            cached = prompt_cache.get_cached_prompt(
                self.ontology_name, ontology_hash,
            )
            if cached:
                self._grounding_prompt = cached
                return cached

        # Analyze ontology
        logger.info(f"  🔬 Analyzing ontology {self.ontology_name}…")
        self._analyzer = OntologyAnalyzer(self.ontology_name, self.ontology_source)
        analysis = self._analyzer.analyze()
        context_text = self._analyzer.build_context_text()

        # Generate prompt via LLM
        logger.info(f"  🤖 Generating grounding prompt via LLM…")
        generated_prompt = self._generate_grounding_prompt(
            box=box,
            analysis=analysis,
            context_text=context_text,
            domain_hint=domain_hint,
            retry_max=retry_max,
            retry_backoff=retry_backoff,
        )
        if not generated_prompt:
            return None

        self._grounding_prompt = generated_prompt

        # Save to cache
        if prompt_cache:
            prompt_cache.save_prompt(
                ontology_name=self.ontology_name,
                ontology_hash=ontology_hash,
                prompt_text=generated_prompt,
                analysis_summary=json.dumps(
                    analysis, ensure_ascii=False, default=str,
                )[:10_000],
            )

        return generated_prompt

    def _generate_grounding_prompt(
        self,
        *,
        box: Box,
        analysis: Dict[str, Any],
        context_text: str,
        domain_hint: str,
        retry_max: int,
        retry_backoff: float,
    ) -> Optional[str]:
        """Use LLM to auto-generate a grounding prompt from the ontology analysis."""
        meta_prompt = _prompt_manager.get_prompt(
            "ontology_prompt_generator",
            ontology_name=self.ontology_name,
            ontology_format=analysis.get("format", "unknown"),
            ontology_description=analysis.get("description", ""),
            domain_hint=domain_hint or "general",
            num_classes=analysis.get("num_classes", 0),
            num_hierarchy=analysis.get("num_hierarchy_relations", 0),
            num_properties=analysis.get("num_properties", 0),
            ontology_context=context_text,
        )

        try:
            generated = call_llm_with_retry(
                box.llm_model,
                meta_prompt,
                f"prompt-gen-{self.ontology_name}",
                retry_max,
                retry_backoff,
            )
            generated = generated.strip()

            if len(generated) < 100:
                logger.error(
                    f"Generated prompt too short ({len(generated)} chars)"
                )
                return None

            logger.info(
                f"  ✅ Prompt generated for {self.ontology_name} "
                f"({len(generated)} chars)"
            )
            return generated
        except Exception as exc:
            logger.error(
                f"Failed to generate prompt for {self.ontology_name}: {exc}"
            )
            return None

    def _compute_ontology_hash(self) -> str:
        """SHA-256 prefix of the ontology file for cache invalidation."""
        try:
            content = self.ontology_source.read_bytes()
            return hashlib.sha256(content).hexdigest()[:16]
        except Exception:
            return "unknown"

    # ── Per-model prompting ──────────────────────────────────────────────

    def _build_model_prompt(
        self,
        grounding_prompt_template: str,
        uid: str,
        record: Dict[str, Any],
        model_text: str,
    ) -> str:
        """Build the final prompt to ground a single guided model."""
        titulo = record.get("titulo", "")
        ano = record.get("ano", "")
        autores = record.get("autores", [])
        if isinstance(autores, list):
            autores = ", ".join(autores)

        return (
            f"{grounding_prompt_template}\n\n"
            f"Metadata:\n"
            f"- UID: {uid}\n"
            f"- Title: {titulo}\n"
            f"- Year: {ano}\n"
            f"- Authors: {autores}\n\n"
            f"GUIDED MODEL (input):\n"
            f"{model_text[:120_000]}\n\n"
            f"Output rules:\n"
            f"- Return ONLY valid Prolog (facts/rules), no markdown, no explanations.\n"
            f"- Preserve predicates already used in the pipeline.\n"
            f"- You may add complementary facts for {self.ontology_name} alignment, "
            f"but do not break existing ones.\n"
            f"- Avoid exact duplicate facts.\n"
        )

    # ── File helpers ─────────────────────────────────────────────────────

    @staticmethod
    def _write_merged_file(
        results: List[Dict[str, Any]], merged_file: Path,
    ) -> int:
        """Merge all successful grounded models into a single ``.pl`` file."""
        ok_files = [
            Path(r["output_file"])
            for r in results
            if "error" not in r and r.get("output_file")
        ]
        with open(merged_file, "w", encoding="utf-8") as out:
            out.write("% ============================================\n")
            out.write("% KOA ONTOLOGY GROUNDED MODELS\n")
            out.write("% ============================================\n\n")
            for path in ok_files:
                if not path.exists():
                    continue
                content = path.read_text(encoding="utf-8")
                out.write(f"% ---- {path.name} ----\n")
                out.write(content)
                out.write("\n\n")
        return len(ok_files)

    def __repr__(self) -> str:
        return (
            f"GenericOntologyGroundingJob("
            f"ontology={self.ontology_name!r}, "
            f"source={self.ontology_source.name!r})"
        )
