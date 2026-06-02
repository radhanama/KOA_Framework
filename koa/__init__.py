"""KOA framework package.

An *instance* layer can be spliced into this package's ``__path__`` so that
instance-provided modules — ``koa.shared.cases.<case>``, instance factories, … —
resolve as part of the ``koa`` namespace, overriding framework defaults.

This is **opt-in** via the ``KOA_INSTANCE`` env var: e.g. ``KOA_INSTANCE=bndes``
splices ``KOA/instances/bndes/koa`` (inserted BEFORE the framework so the
instance wins on name clashes). Without it the framework stays generic — no
instance is loaded. When the framework is pip-installed on its own (no sibling
``instances`` dir), this is a silent no-op regardless.
"""
import os as _os
from pathlib import Path as _Path

_KOA_ROOT = _Path(__file__).resolve().parents[1]  # KOA/koa -> KOA
_INSTANCE = _os.getenv("KOA_INSTANCE", "").strip()
if _INSTANCE:
    _INSTANCE_KOA = _KOA_ROOT / "instances" / _INSTANCE / "koa"
    if _INSTANCE_KOA.is_dir():
        _instance_str = str(_INSTANCE_KOA)
        if _instance_str not in [str(p) for p in __path__]:
            __path__.insert(0, _instance_str)
