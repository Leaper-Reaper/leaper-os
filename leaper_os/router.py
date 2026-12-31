"""Role-based, provider-neutral model selection."""

from __future__ import annotations

from collections.abc import Iterable

from .models import DataClassification, ModelProfile, Task


class RoutingError(RuntimeError):
    pass


class RoleRouter:
    """Selects the best eligible profile using deliberately simple starter scoring."""

    def __init__(self, profiles: Iterable[ModelProfile]) -> None:
        self._profiles = tuple(profiles)

    def select(
        self,
        task: Task,
        remaining_budget: int,
        data_classification: DataClassification,
    ) -> ModelProfile:
        candidates = [
            profile
            for profile in self._profiles
            if profile.available
            and task.role in profile.supported_roles
            and data_classification in profile.allowed_data_classifications
            and profile.estimated_cost_units <= remaining_budget
        ]
        if not candidates:
            raise RoutingError(
                f"役割 {task.role.value} に対し、予算・データ区分・可用性を満たすプロバイダーがありません。"
            )

        # Quality is rewarded; cost and latency are penalties. Replace these
        # illustrative constants with measured data before production use.
        def score(profile: ModelProfile) -> float:
            quality = profile.quality_by_role.get(task.role, 0.0)
            cost_penalty = 0.03 * profile.estimated_cost_units
            latency_penalty = min(profile.estimated_latency_ms / 10_000, 0.20)
            return quality - cost_penalty - latency_penalty

        return max(candidates, key=score)
