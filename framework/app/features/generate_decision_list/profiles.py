"""Decision profiles for the decision_list job (KOA Step 7) — framework layer.

The decision_list classifies a case into ranked alternatives. The *axis* of
classification is domain-specific, so the framework owns only:

  * the ``DecisionProfile`` / ``DecisionLevelSpec`` data shapes;
  * a set of reusable *adherence* primitives (proportion of decision criteria
    the competency answers support) — the most domain-neutral axis, used by the
    generic default profile and freely reusable by instances;
  * ``select_profile(box)``, which simply returns whatever profile the active
    instance registered on the Box, falling back to the generic default.

Concrete, domain-flavoured profiles live in the instances, not here:

  * BNDES security/criticality → ``KOA/project`` (registered on the Box).
  * QuemPUC academic/adherence → the QuemPUC instance (registered on the Box).

An instance registers its profile via ``box.artifacts['decision_profile']``
(typically inside its ``populate_box_with_*_case`` hook).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from app.features.generate_decision_list import service as _svc


@dataclass(frozen=True)
class DecisionLevelSpec:
    level: str          # one of DecisionLevel: critical|high|medium|low|insufficient
    label: str
    scorer: Callable[[dict, int, int], float]  # (signal_state, threshold, open_gap_count) -> score


@dataclass(frozen=True)
class DecisionProfile:
    profile_id: str
    axis_label: str     # e.g. "criticidade" | "aderência" — used in notes
    signal_aliases: dict[str, tuple[str, ...]]
    levels: tuple[DecisionLevelSpec, ...]
    build_signal_state: Callable[[Any, dict], dict]
    resolve_recommended: Callable[[dict, int], str]


# ── Reusable adherence primitives (generic, domain-neutral) ────────────────
# Adherence = proportion of decision criteria (competency questions) that the
# deterministic framework supported. No domain vocabulary / alias matching —
# every criterion becomes one signal whose score is its support strength.

def adherence_build_signal_state(answers, link_by_criterion) -> dict:
    """One signal per competency answer; score = answer support strength."""
    signal_state: dict[str, dict] = {}
    for idx, answer in enumerate(answers):
        link = link_by_criterion.get(answer.criterion_id)
        signal_state[f"criterion_{idx:02d}_{answer.criterion_id}"] = {
            "score": _svc.answer_score(answer.answer_status),
            "answer_id": answer.answer_id,
            "criterion_id": answer.criterion_id,
            "link_id": link.link_id if link else None,
            "gap_ids": list(link.gap_ids) if link else [],
            "contradictory": bool(link and link.contradictory_condition_ids),
        }
    return signal_state


def adherence_ratios(signal_state: dict) -> tuple[float, int, int, int]:
    total = len(signal_state) or 1
    supported = sum(1 for s in signal_state.values() if s["score"] >= 0.75)
    partial = sum(1 for s in signal_state.values() if 0.35 <= s["score"] < 0.75)
    return supported / total, supported, partial, total


def adherence_resolve(signal_state: dict, threshold: int) -> str:
    ratio, supported, partial, total = adherence_ratios(signal_state)
    if supported == 0 and partial == 0:
        return "insufficient"
    if ratio >= 0.99:
        return "critical"     # full adherence
    if ratio >= 0.6:
        return "high"
    if ratio >= 0.34 or (supported + partial) / total >= 0.5:
        return "medium"
    return "low"


def adherence_score_full(s, t, g):
    ratio, supported, partial, total = adherence_ratios(s)
    return ratio + (0.1 if ratio >= 0.99 else 0.0)

def adherence_score_high(s, t, g):
    ratio, supported, partial, total = adherence_ratios(s)
    return (0.7 * ratio) + (0.15 if ratio >= 0.6 else 0.0)

def adherence_score_medium(s, t, g):
    ratio, supported, partial, total = adherence_ratios(s)
    return 0.3 + 0.4 * ratio + 0.1 * (partial / total)

def adherence_score_low(s, t, g):
    ratio, supported, partial, total = adherence_ratios(s)
    return 0.4 if (0 < supported + partial and ratio < 0.34) else 0.15

def adherence_score_insufficient(s, t, g):
    ratio, supported, partial, total = adherence_ratios(s)
    no_evidence = supported == 0 and partial == 0
    return (0.6 if no_evidence else 0.2) + 0.05 * g


def build_adherence_profile(
    *,
    profile_id: str,
    axis_label: str,
    labels: dict[str, str],
) -> DecisionProfile:
    """Assemble an adherence-based ``DecisionProfile`` with caller-chosen labels.

    Instances reuse this to get the generic adherence behaviour under their own
    domain wording (e.g. QuemPUC's "Aderência …" labels).
    """
    return DecisionProfile(
        profile_id=profile_id,
        axis_label=axis_label,
        signal_aliases={},
        levels=(
            DecisionLevelSpec("critical", labels["critical"], adherence_score_full),
            DecisionLevelSpec("high", labels["high"], adherence_score_high),
            DecisionLevelSpec("medium", labels["medium"], adherence_score_medium),
            DecisionLevelSpec("low", labels["low"], adherence_score_low),
            DecisionLevelSpec("insufficient", labels["insufficient"], adherence_score_insufficient),
        ),
        build_signal_state=adherence_build_signal_state,
        resolve_recommended=adherence_resolve,
    )


# ── Generic default profile (domain-neutral) ───────────────────────────────

GENERIC_PROFILE = build_adherence_profile(
    profile_id="generic_adherence",
    axis_label="classificação",
    labels={
        "critical": "Classificação máxima",
        "high": "Classificação alta",
        "medium": "Classificação média",
        "low": "Classificação baixa",
        "insufficient": "Evidência insuficiente para classificar",
    },
)


def select_profile(box) -> DecisionProfile:
    """Return the decision profile the active instance registered on the Box.

    Instances register a ``DecisionProfile`` under ``box.artifacts['decision_profile']``
    (e.g. in their ``populate_box_with_*_case`` hook). When none is registered,
    the framework falls back to the generic adherence profile.
    """
    try:
        registered = box.artifacts.get("decision_profile")
    except Exception:
        registered = None
    if isinstance(registered, DecisionProfile):
        return registered
    return GENERIC_PROFILE
