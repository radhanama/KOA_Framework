"""Generic record-processing job with resume, progress & pacing.

Provides a reusable base for any pipeline job that iterates over a list
of records (dicts), calls an LLM for each one, and saves results as
individual files.  Subclasses only override:

- ``_build_prompt(record, **kwargs)`` — build the LLM prompt
- ``_output_filename(record)``        — choose the output filename
- ``_stage_name``                     — human-readable stage name

All orchestration (resume support, progress logging with ETA, pausing
between requests, periodic checkpoints) is handled here.

Usage::

    class MyOnboardingJob(RecordProcessingJob):
        _stage_name = "Onboarding"
        _file_suffix = ".pl"
        _label_prefix = "S1"

        def _build_prompt(self, record, **context):
            return f"Convert {record['titulo']} ..."

    job = MyOnboardingJob(llm_model)
    box = job.execute(box)
"""

import time
import logging
from abc import abstractmethod
from pathlib import Path
from typing import Dict, List, Any, Set

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.llm.utils import call_llm_with_retry

logger = logging.getLogger(__name__)


def find_completed_record_ids(directory: Path, suffix: str = ".pl") -> Set[str]:
    """Scan *directory* for ``KOA_<id><suffix>`` files and return the ids."""
    completed: Set[str] = set()
    if directory.exists():
        for path in directory.iterdir():
            if (
                path.name.startswith("KOA_")
                and path.name.endswith(suffix)
                and path.stat().st_size > 10
            ):
                record_id = path.name[4 : -len(suffix)]
                completed.add(record_id)
    return completed


class RecordProcessingJob(Job):
    """Base class for "list-of-records → LLM → one file per record" jobs.

    Constructor parameters
    ~~~~~~~~~~~~~~~~~~~~~~
    llm_model
        Any object with ``.generate_content(prompt) → response`` where
        ``response.text`` is the generated string.
    sleep_between : float
        Seconds to pause between consecutive LLM calls (rate-limit).
    retry_max / retry_backoff : int / float
        Passed to ``call_llm_with_retry``.
    resume : bool
        If *True*, skip records whose output files already exist.

    Subclass hooks
    ~~~~~~~~~~~~~~
    _stage_name : str
        Printed in log messages (e.g. ``"Onboarding"``).
    _file_suffix : str
        Extension used for output files and resume scanning (default ``".pl"``).
    _label_prefix : str
        Prefix for the label passed to ``call_llm_with_retry`` (e.g. ``"S1"``).
    _output_subdir_name : str
        Subdirectory under ``box.output_dir`` for this stage's output.
    _build_prompt(record, **context) → str
        Must be overridden — builds the LLM prompt for one record.
    _pre_execute(box) → dict
        Optional — return a dict of extra context passed to ``_build_prompt``.
    _post_execute(box, results) → Box
        Optional — store results in box.  Default stores under conventional
        artifact keys.
    """

    # ── Subclass configuration ───────────────────────────────────────────

    _stage_name: str = "RecordProcessing"
    _file_suffix: str = ".pl"
    _label_prefix: str = "R"
    _output_subdir_name: str = "records"

    def __init__(
        self,
        llm_model,
        *,
        sleep_between: float = 1.0,
        retry_max: int = 3,
        retry_backoff: float = 30.0,
        resume: bool = True,
    ):
        self.llm_model = llm_model
        self.sleep_between = sleep_between
        self.retry_max = retry_max
        self.retry_backoff = retry_backoff
        self.resume = resume

    # ── Job interface ────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        records = box.artifacts.get("records", [])
        if not records:
            logger.warning(f"{self._stage_name}: no records in box")
            return False
        return True

    def execute(self, box: Box) -> Box:
        records = box.artifacts["records"]
        output_subdir = Path(box.output_dir) / self._output_subdir_name
        output_subdir.mkdir(parents=True, exist_ok=True)

        context = self._pre_execute(box)
        results = self._process_all_records(records, output_subdir, context)
        return self._post_execute(box, results, output_subdir)

    # ── Hooks for subclasses ─────────────────────────────────────────────

    @abstractmethod
    def _build_prompt(self, record: Dict[str, Any], **context) -> str:
        """Build the LLM prompt for a single record."""
        ...

    def _pre_execute(self, box: Box) -> Dict[str, Any]:
        """Extract extra context from *box* before processing begins.

        Override to pull ontology context, bootstrap text, etc.
        The returned dict is unpacked as ``**context`` into ``_build_prompt``.
        """
        return {}

    def _post_execute(
        self,
        box: Box,
        results: List[Dict[str, Any]],
        output_subdir: Path,
    ) -> Box:
        """Store *results* in *box* after processing completes.

        Override to use non-default artifact keys.
        """
        prefix = self._output_subdir_name
        box.artifacts[f"{prefix}_results"] = results
        box.artifacts[f"{prefix}_models"] = [
            r["output_file"] for r in results if "error" not in r
        ]
        box.artifacts[f"{prefix}_dir"] = str(output_subdir)
        box.artifacts[f"{prefix}_completed"] = True
        return box

    def _output_filename(self, record: Dict[str, Any]) -> str:
        """Return the output filename (without directory) for *record*."""
        return f"KOA_{record['uid']}{self._file_suffix}"

    # ── Orchestration (shared by all subclasses) ─────────────────────────

    def _process_all_records(
        self,
        records: List[Dict[str, Any]],
        output_subdir: Path,
        context: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        logger.info(f"=== {self._stage_name} ===")

        results = self._load_previously_processed(output_subdir)
        already_done_ids = {r["uid"] for r in results}

        pending = [r for r in records if r["uid"] not in already_done_ids]
        total = len(records)
        done = len(already_done_ids)
        errors = 0
        t0 = time.time()

        logger.info(f"  📋 Total: {total} | Done: {done} | Pending: {len(pending)}")

        for i, record in enumerate(pending):
            seq = done + i + 1
            self._log_progress(i, len(pending), seq, total, t0)

            prompt = self._build_prompt(record, **context)
            result = self._convert_single_record(record, prompt, seq, output_subdir)
            results.append(result)

            if "error" in result:
                errors += 1

            self._pause_between_requests(i, len(pending))
            self._log_checkpoint_if_needed(i, results, seq, errors)

        ok = sum(1 for r in results if "error" not in r)
        mins = (time.time() - t0) / 60
        logger.info(
            f"  📊 {self._stage_name}: {ok}/{total} "
            f"({errors} errors, {mins:.1f}min)"
        )
        return results

    # ── Resume ───────────────────────────────────────────────────────────

    def _load_previously_processed(self, stage_dir: Path) -> List[Dict[str, Any]]:
        if not self.resume:
            return []

        done_ids = find_completed_record_ids(stage_dir, self._file_suffix)
        if not done_ids:
            return []

        logger.info(f"  ♻️  Resume: {len(done_ids)} already processed")
        results: List[Dict[str, Any]] = []
        for rid in done_ids:
            path = stage_dir / f"KOA_{rid}{self._file_suffix}"
            if path.exists():
                content = path.read_text(encoding="utf-8")
                results.append({
                    "uid": rid,
                    "output_file": str(path),
                    "size": len(content),
                    "num_facts": content.count("."),
                })
        return results

    # ── Single-record LLM call ───────────────────────────────────────────

    def _call_llm(self, prompt: str, record: Dict[str, Any], **context) -> str:
        """Call the LLM and return the generated text.

        Override this hook to use multi-part generation (e.g.
        ``OntologyGenerationAgent.generate_from_content``) instead of the
        default single-shot ``call_llm_with_retry``.

        The default implementation calls ``call_llm_with_retry`` once.
        """
        return call_llm_with_retry(
            self.llm_model, prompt, "",
            self.retry_max, self.retry_backoff,
        )

    def _convert_single_record(
        self,
        record: Dict[str, Any],
        prompt: str,
        sequence_number: int,
        stage_dir: Path,
    ) -> Dict[str, Any]:
        record_id = record["uid"]
        label = f"{self._label_prefix}-{sequence_number}"
        try:
            text = self._call_llm(prompt, record)
            out = stage_dir / self._output_filename(record)
            out.write_text(text, encoding="utf-8")
            logger.info(f"    ✅ {out.name} ({len(text)} chars)")
            return {
                "uid": record_id,
                "output_file": str(out),
                "size": len(text),
                "num_facts": text.count("."),
            }
        except Exception as exc:
            logger.error(f"    ❌ {exc}")
            return {"uid": record_id, "error": str(exc)}

    # ── Progress / pacing ────────────────────────────────────────────────

    @staticmethod
    def _log_progress(idx, pending, seq, total, t0):
        elapsed = time.time() - t0
        rps = (idx + 1) / elapsed if elapsed > 1 and idx > 0 else 0
        eta = (pending - idx) / rps / 60 if rps > 0 else 0
        logger.info(f"  [{seq}/{total}] (ETA: {eta:.0f}min)")

    def _pause_between_requests(self, idx, pending):
        if idx < pending - 1:
            time.sleep(self.sleep_between)

    @staticmethod
    def _log_checkpoint_if_needed(idx, results, seq, errors):
        if (idx + 1) % 50 == 0:
            ok = sum(1 for r in results if "error" not in r)
            logger.info(f"  ── Checkpoint: {ok}/{seq} ok, {errors} errors ──")
