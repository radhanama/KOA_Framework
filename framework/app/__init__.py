"""Framework package for .

When the framework runs as the root ``app`` package (e.g. the standalone
KOA/project container, where ``app`` resolves here via PYTHONPATH), splice the
sibling ``project/app`` layer into this package's ``__path__`` so that
project-provided modules — ``app.shared.cases.<case>``, project factories, … —
resolve as part of the same ``app`` namespace.

Order matters: the project layer is inserted BEFORE the framework so that
project-level overrides win when the same module name exists in both layers.
This mirrors the splice the QuemPUC instance does in its own ``app/__init__``;
the framework itself stays generic — it never imports anything case-specific,
it only makes the project layer reachable. When no sibling project exists
(e.g. the framework installed on its own), this is a silent no-op.
"""
from pathlib import Path as _Path

_KOA_ROOT = _Path(__file__).resolve().parents[2]  # KOA/framework/app -> KOA
_PROJECT_APP = _KOA_ROOT / "project" / "app"
if _PROJECT_APP.is_dir():
    _project_app_str = str(_PROJECT_APP)
    if _project_app_str not in [str(p) for p in __path__]:
        __path__.insert(0, _project_app_str)
