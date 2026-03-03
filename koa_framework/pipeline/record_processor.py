"""RecordProcessor — orchestration helper for "list-of-records → LLM → files" jobs.

This is a **plain helper class**, not a Job subclass.
Jobs compose it instead of inheriting from it, keeping the inheritance
tree flat (Job → ConcreteJob, max 2 levels).

Usage::

    class OnboardingJob(Job):
        def __init__(self, llm_model, ...):
            self._processor = RecordProcessor(llm_model, ...)

        def execute(self, box):
            records = box.artifacts["records"]
            output_dir = Path(box.output_dir) / "onboarding"
            results = self._processor.run(
                records, output_dir,
                build_prompt=self._build_prompt,
                output_filename=lambda r: f"KOA_{r['uid']}.pl",
            )
            box.artifacts["onboarding_results"] = results
            return box
"""

import time
import logging
from pathlib import Path
from typing import Callable, Dict, List, Any, Set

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


class RecordProcessor:
    """Orchestrates iterating over records, calling an LLM, and writing output files.

    This is a *composition helper*, not a base class.  Inject it into jobs
    instead of inheriting from a RecordProcessingJob.

    Parameters
    ----------
    call_llm : callable
        ``call_llm(prompt, record) → str``  — performs the actual LLM call.
        If not provided, falls back to ``call_llm_with_retry`` with the
        supplied ``llm_model``.
    llm_model : optional
        Used only when ``call_llm`` is not provided.
    sleep_between : float
        Seconds to pause between consecutive LLM calls.
    retry_max / retry_backoff : int / float
        Retry parameters for the default LLM caller.
    resume : bool
        Skip records whose output files already exist.
    stage_name : str
        Label used in log messages.
    file_suffix : str
        Extension for output files and resume scanning.
    label_prefix : str
        Short prefix in per-record log lines.
    """

    def __init__(
        self,
        *,
        call_llm: Callable[[str, Dict[str, Any]], str] | None = None,
        llm_model=None,
        sleep_between: float = 1.0,
        retry_max: int = 3,
        retry_backoff: float = 30.0,
        resume: bool = True,
        stage_name: str = "RecordProcessor",
        file_suffix: str = ".pl",
        label_prefix: str = "R",
    ):
        self._call_llm_fn = call_llm
        self.llm_model = llm_model
        self.sleep_between = sleep_between
        self.retry_max = retry_max
        self.retry_backoff = retry_backoff
        self.resume = resume
        self.stage_name = stage_name
        self.file_suffix = file_suffix
        self.label_prefix = label_prefix

    # ── Public API ───────────────────────────────────────────────────────

    def run(
        self,
        records: List[Dict[str, Any]],
        output_dir: Path,
        *,
        build_prompt: Callable[[Dict[str, Any]], str],
        output_filename: Callable[[Dict[str, Any]], str] | None = None,
        context: Dict[str, Any] | None = None,
    ) -> List[Dict[str, Any]]:
        """Process all records and return a results list.

        Parameters
        ----------
        records : list
            Each item must have a ``uid`` key.
        output_dir : Path
            Directory where output files are written (created if missing).
        build_prompt : callable
            ``build_prompt(record) → str``  — builds the LLM prompt.
        output_filename : callable, optional
            ``output_filename(record) → str``  — file name (no dir).
            Defaults to ``KOA_{uid}{suffix}``.
        context : dict, optional
            Extra values passed to ``build_prompt`` as keyword args.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        ctx = context or {}

        results = self._load_previously_processed(output_dir)
        already_done_ids = {r["uid"] for r in results}

        pending = [r for r in records if r["uid"] not in already_done_ids]
        total = len(records)
        done = len(already_done_ids)
        errors = 0
        t0 = time.time()

        logger.info(f"=== {self.stage_name} ===")
        logger.info(f"  📋 Total: {total} | Done: {done} | Pending: {len(pending)}")

        _get_filename = output_filename or (
            lambda r: f"KOA_{r['uid']}{self.file_suffix}"
        )

        for i, record in enumerate(pending):
            seq = done + i + 1
            self._log_progress(i, len(pending), seq, total, t0)

            prompt = build_prompt(record, **ctx)
            result = self._convert_one(record, prompt, seq, output_dir, _get_filename)
            results.append(result)

            if "error" in result:
                errors += 1

            self._pause(i, len(pending))
            self._checkpoint(i, results, seq, errors)

        ok = sum(1 for r in results if "error" not in r)
        mins = (time.time() - t0) / 60
        logger.info(
            f"  📊 {self.stage_name}: {ok}/{total} ({errors} errors, {mins:.1f}min)"
        )
        return results

    # ── Resume ───────────────────────────────────────────────────────────

    def _load_previously_processed(self, stage_dir: Path) -> List[Dict[str, Any]]:
        if not self.resume:
            return []
        done_ids = find_completed_record_ids(stage_dir, self.file_suffix)
        if not done_ids:
            return []
        logger.info(f"  ♻️  Resume: {len(done_ids)} already processed")
        results: List[Dict[str, Any]] = []
        for rid in done_ids:
            path = stage_dir / f"KOA_{rid}{self.file_suffix}"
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

    def _call_llm(self, prompt: str, record: Dict[str, Any]) -> str:
        if self._call_llm_fn is not None:
            return self._call_llm_fn(prompt, record)
        return call_llm_with_retry(
            self.llm_model, prompt, "",
            self.retry_max, self.retry_backoff,
        )

    def _convert_one(
        self,
        record: Dict[str, Any],
        prompt: str,
        seq: int,
        stage_dir: Path,
        filename_fn: Callable,
    ) -> Dict[str, Any]:
        record_id = record["uid"]
        try:
            text = self._call_llm(prompt, record)
            out = stage_dir / filename_fn(record)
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

    def _pause(self, idx, pending):
        if idx < pending - 1:
            time.sleep(self.sleep_between)

    @staticmethod
    def _checkpoint(idx, results, seq, errors):
        if (idx + 1) % 50 == 0:
            ok = sum(1 for r in results if "error" not in r)
            logger.info(f"  ── Checkpoint: {ok}/{seq} ok, {errors} errors ──")
