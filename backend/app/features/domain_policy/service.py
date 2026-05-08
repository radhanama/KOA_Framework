from app.features.domain_policy.schemas import DomainGapResolution, DomainPolicyItem, DomainPolicySnapshot


class DomainPolicyService:
    PROFILE_ID = "bndes_information_security"
    PROFILE_NAME = "BNDES information security decision profile"
    PROFILE_VERSION = "2026.03"

    DEFAULT_ITEMS: tuple[DomainPolicyItem, ...] = (
        DomainPolicyItem(
            policy_key="criticality_high_threshold",
            label="High cybersecurity criticality threshold",
            description="Rule used to classify a contract as high cybersecurity criticality.",
            resolution_kind="threshold",
            selected_option="two_major_factors",
            allowed_options=[
                "one_major_factor",
                "two_major_factors",
                "three_or_more_factors",
                "must_include_critical_process",
            ],
            formal_rule=(
                "high_criticality if at least two major factors are present among "
                "privileged access, sensitive information, critical process support, and long-term dependency"
            ),
            source="default",
            rationale="Conservative default to avoid overclassifying contracts from a single isolated signal.",
        ),
        DomainPolicyItem(
            policy_key="remote_admin_equivalence",
            label="Remote administrative access equivalence",
            description="Whether remote administrative access should count as privileged access.",
            resolution_kind="equivalence",
            selected_option="equivalent",
            allowed_options=["equivalent", "partially_equivalent", "not_equivalent"],
            formal_rule="remote administrative access counts as privileged access unless explicitly limited to non-administrative support",
            source="default",
        ),
        DomainPolicyItem(
            policy_key="subcontracting_risk_effect",
            label="Subcontracting effect on cybersecurity criticality",
            description="How subcontracting should affect the risk/criticality interpretation.",
            resolution_kind="scope_rule",
            selected_option="contextual_increase",
            allowed_options=["ignore", "contextual_increase", "always_increase"],
            formal_rule="subcontracting increases criticality only when combined with access, data handling, or critical process support",
            source="default",
        ),
        DomainPolicyItem(
            policy_key="indirect_evidence_inference",
            label="Indirect evidence inference",
            description="Whether contextual or indirect evidence can count when the contract does not state a criterion explicitly.",
            resolution_kind="scope_rule",
            selected_option="strict_only",
            allowed_options=["strict_only", "allow_contextual_support", "allow_contextual_inference"],
            formal_rule="indirect or contextual evidence counts only when explicitly allowed by the analyst for this case",
            source="default",
            rationale="Conservative default to avoid over-inferring cybersecurity conclusions from generic contractual language.",
        ),
        DomainPolicyItem(
            policy_key="conflict_resolution_priority",
            label="Conflict resolution priority",
            description="How the framework should behave when supportive and restrictive evidence coexist.",
            resolution_kind="conflict_resolution",
            selected_option="request_human_confirmation",
            allowed_options=["request_human_confirmation", "prefer_restrictive_evidence", "prefer_supportive_evidence"],
            formal_rule="when supportive and restrictive evidence coexist for the same condition, keep the issue open and request human confirmation",
            source="default",
        ),
    )

    def build_snapshot(self, commitments: list[object]) -> DomainPolicySnapshot:
        items_by_key = {item.policy_key: item.model_copy(deep=True) for item in self.DEFAULT_ITEMS}
        applied = 0
        for commitment in commitments:
            policy_key = getattr(commitment, "policy_key", None)
            selected_option = getattr(commitment, "selected_option", None)
            if not policy_key or policy_key not in items_by_key or not selected_option:
                continue
            current = items_by_key[policy_key]
            formal_rule = getattr(commitment, "formal_rule", None) or current.formal_rule
            items_by_key[policy_key] = current.model_copy(
                update={
                    "selected_option": selected_option,
                    "formal_rule": formal_rule,
                    "source": "human_commitment",
                    "rationale": getattr(commitment, "rationale", None) or current.rationale,
                }
            )
            applied += 1

        return DomainPolicySnapshot(
            profile_id=self.PROFILE_ID,
            profile_name=self.PROFILE_NAME,
            profile_version=self.PROFILE_VERSION,
            domain="bndes_information_security",
            items=list(items_by_key.values()),
            commitments_applied=applied,
            notes=[
                "The policy snapshot combines framework defaults with human clarification commitments.",
                "Human commitments override default domain-policy items when they target the same policy key.",
            ],
        )

    def get_item(self, snapshot: DomainPolicySnapshot, policy_key: str) -> DomainPolicyItem | None:
        for item in snapshot.items:
            if item.policy_key == policy_key:
                return item
        return None

    def build_resolution(
        self,
        *,
        policy_key: str,
        selected_option: str,
        affected_stages: list[str],
        expected_after_state: str,
        metadata: dict | None = None,
    ) -> DomainGapResolution:
        default_item = next(
            (item for item in self.DEFAULT_ITEMS if item.policy_key == policy_key),
            None,
        )
        formal_rule = default_item.formal_rule if default_item is not None else selected_option
        return DomainGapResolution(
            policy_key=policy_key,
            selected_option=selected_option,
            formal_rule=formal_rule,
            affected_stages=affected_stages,
            expected_after_state=expected_after_state,
            metadata=metadata or {},
        )
