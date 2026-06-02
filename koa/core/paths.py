"""Project paths.

``ARTIFACTS_DIR`` is scratch space where pipeline jobs persist intermediate
JSON outputs so successive jobs can read upstream results by path. The
canonical durable store is Postgres (see ``pipeline_artifact_store`` in
the QuemPUC instance); the disk copy is ephemeral and can be wiped.

By default ``ARTIFACTS_DIR`` lives at ``/tmp/koa_artifacts`` to keep run
data out of the source tree. Override with the ``KOA_ARTIFACTS_DIR``
environment variable when a project needs a stable location.
"""
import os
from pathlib import Path


APP_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = APP_DIR.parent
PROJECT_DIR = BACKEND_DIR.parent

_override = os.getenv("KOA_ARTIFACTS_DIR")
ARTIFACTS_DIR = Path(_override) if _override else Path("/tmp/koa_artifacts")
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
