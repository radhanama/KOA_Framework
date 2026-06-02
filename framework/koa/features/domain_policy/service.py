"""Domain policy service — generic, decoupled from any specific case.

The framework knows nothing about specific domains. Default policy items,
profile name and domain identifier are passed in via the constructor or
read from the Box at runtime. Projects build the service with their own
values (see ``project/app/factories.py``).
"""
from koa.features.domain_policy.schemas import (
    DomainGapResolution,  # noqa: F401  re-exported
    DomainPolicyItem,
    DomainPolicySnapshot,
)


class DomainPolicyService:
    """Apply human commitments on top of a set of default policy items.

    All identifiers (``profile_id``, ``profile_name``, ``domain``) and the
    default policy items come from the caller — the framework remains
    completely generic.
    """

    def __init__(
        self,
        *,
        profile_id: str = "generic",
        profile_name: str = "Generic decision profile",
        profile_version: str = "1.0",
        domain: str = "generic",
        default_items: tuple[DomainPolicyItem, ...] = (),
    ) -> None:
        self.profile_id = profile_id
        self.profile_name = profile_name
        self.profile_version = profile_version
        self.domain = domain
        self.default_items = default_items

    def build_snapshot(self, commitments: list[object]) -> DomainPolicySnapshot:
        items_by_key = {item.policy_key: item.model_copy(deep=True) for item in self.default_items}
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
            profile_id=self.profile_id,
            profile_name=self.profile_name,
            profile_version=self.profile_version,
            domain=self.domain,
            items=list(items_by_key.values()),
            commitments_applied=applied,
            notes=[
                "The policy snapshot combines default policy items with human clarification commitments.",
                "Human commitments override default policy items when they target the same policy key.",
            ],
        )

    def get_item(self, snapshot: DomainPolicySnapshot, policy_key: str) -> DomainPolicyItem | None:
        for item in snapshot.items:
            if item.policy_key == policy_key:
                return item
        return None
