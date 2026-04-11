"""Concatenate per-model Prolog files into combined files before merge.

Runs after SemanticBridgeJob and before KoaMergeKBJob.
Combines:
    - artifacts['guided_models']         → KOA_all_guided_models.pl
    - artifacts['semantic_bridge_files'] → KOA_semantic_ground_academic.pl
"""

import logging
from pathlib import Path

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box

logger = logging.getLogger(__name__)


class ConcatenateArtifactsJob(Job):
    """Concatenate per-model files into combined files before merge.

    Box input:
        - artifacts['guided_models']:         list of guided .pl paths
        - artifacts['semantic_bridge_files']: list of bridge .pl paths
        - output_dir: base output directory

    Box output:
        - KOA_all_guided_models.pl written to output_dir
        - KOA_semantic_ground_academic.pl written to output_dir
    """

    def validate(self, box: Box) -> bool:
        return box.output_dir is not None

    def execute(self, box: Box) -> Box:
        output_dir = Path(box.output_dir)
        onboarding_merged_filename = box.artifacts.get(
            "concatenate_onboarding_filename",
            "KOA_all_onboarding_models.pl",
        )
        guided_merged_filename = box.artifacts.get(
            "concatenate_guided_filename",
            "KOA_all_guided_models.pl",
        )
        bridge_merged_filename = box.artifacts.get(
            "concatenate_bridge_filename",
            "KOA_semantic_ground.pl",
        )

        self._concatenate(
            paths=box.artifacts.get("onboarding_models", []),
            dest=output_dir / onboarding_merged_filename,
            label="Onboarding models",
        )

        self._concatenate(
            paths=box.artifacts.get("guided_models", []),
            dest=output_dir / guided_merged_filename,
            label="Guided models",
        )

        self._concatenate(
            paths=box.artifacts.get("semantic_bridge_files", []),
            dest=output_dir / bridge_merged_filename,
            label="Bridge files",
        )

        return box

    @staticmethod
    def _concatenate(paths: list, dest: Path, label: str) -> None:
        """Concatenate *paths* into *dest*, skipping missing files."""
        if not paths:
            return
        written = 0
        with open(dest, "w", encoding="utf-8") as f:
            for raw in paths:
                p = Path(raw)
                if p.exists():
                    f.write(f"\n% ── {p.name} ──\n")
                    f.write(p.read_text(encoding="utf-8"))
                    f.write("\n")
                    written += 1
        logger.info(f"  📎 {label} concatenated → {dest.name} ({written}/{len(paths)} files)")
