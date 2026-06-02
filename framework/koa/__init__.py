"""KOA framework package.

When a sibling ``project`` layer exists on disk (``KOA/project/koa``), splice it
into this package's ``__path__`` so that project-provided modules —
``koa.shared.cases.<case>``, project factories, … — resolve as part of the same
``koa`` namespace.

Order matters: the project layer is inserted BEFORE the framework so that
project-level overrides win when the same module name exists in both layers.
The framework itself stays generic — it never imports anything case-specific, it
only makes the project layer reachable. When no sibling project exists (e.g. the
framework installed on its own), this is a silent no-op.
"""
from pathlib import Path as _Path

_KOA_ROOT = _Path(__file__).resolve().parents[2]  # KOA/framework/koa -> KOA
_PROJECT_KOA = _KOA_ROOT / "project" / "koa"
if _PROJECT_KOA.is_dir():
    _project_koa_str = str(_PROJECT_KOA)
    if _project_koa_str not in [str(p) for p in __path__]:
        __path__.insert(0, _project_koa_str)
