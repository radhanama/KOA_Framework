"""BNDES security/criticality decision profile (KOA Step 7).

Lives in the project layer (not the framework) so the framework stays
domain-agnostic. Registered onto every ``PipelineBox`` via the BNDES
post-init hook (see ``box_setup.populate_box_with_bndes_case``); the
framework's ``select_profile`` then picks it up from ``box.artifacts``.

The classification axis is *cybersecurity criticality*, driven by named
security signals (hosts data, privileged access, critical process, …) matched
against the competency answers. The scoring primitives are the framework's
generic ones; this module only binds them to the BNDES signal vocabulary.
"""
from __future__ import annotations

from app.features.generate_decision_list import service as _svc
from app.features.generate_decision_list.profiles import (
    DecisionLevelSpec,
    DecisionProfile,
)


_SECURITY_SIGNAL_ALIASES: dict[str, tuple[str, ...]] = {
    "hosts_data_or_systems": ("hospeda dados", "hospeda dados ou sistemas", "hosts data or systems"),
    "identity_network_security": ("opera identidade", "opera identidade redes seguranca", "identity", "redes", "networks", "seguranca", "security"),
    "sensitive_information": ("informacao sensivel", "informacoes sensiveis", "dados pessoais", "sigilosas", "sensitive information", "personal data"),
    "privileged_access": ("acesso administrativo", "acesso privilegiado", "administrative access", "privileged access"),
    "critical_process": ("processo critico", "sistema principal", "servico essencial", "critical process", "core system", "essential service"),
    "only_admin_support": ("apenas suporte administrativo", "only administrative support"),
    "subcontracting": ("subcontratar", "subcontratacao", "subcontracting"),
    "audit_rights": ("auditoria", "fiscalizacao", "audit", "inspection"),
}


SECURITY_PROFILE = DecisionProfile(
    profile_id="security_criticality",
    axis_label="criticidade",
    signal_aliases=_SECURITY_SIGNAL_ALIASES,
    levels=(
        DecisionLevelSpec("critical", "Criticidade critica", lambda s, t, g: _svc.score_critical(s)),
        DecisionLevelSpec("high", "Criticidade alta", lambda s, t, g: _svc.score_high(s, t)),
        DecisionLevelSpec("medium", "Criticidade media", lambda s, t, g: _svc.score_medium(s)),
        DecisionLevelSpec("low", "Criticidade baixa", lambda s, t, g: _svc.score_low(s)),
        DecisionLevelSpec("insufficient", "Evidencia insuficiente para classificar", lambda s, t, g: _svc.score_insufficient(s, g)),
    ),
    build_signal_state=lambda answers, link_by_criterion: _svc.collect_signal_state(
        answers=answers, signal_aliases=_SECURITY_SIGNAL_ALIASES, link_by_criterion=link_by_criterion,
    ),
    resolve_recommended=_svc.resolve_recommended_level,
)
