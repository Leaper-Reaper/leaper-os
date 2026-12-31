"""Factory for an API-free demo runtime."""

from __future__ import annotations

from .conductor import Conductor
from .governance import GovernanceEngine
from .integration import ResultIntegrator
from .models import DataClassification, ModelProfile, Role
from .providers.mock import MockProvider
from .router import RoleRouter


def create_demo_conductor() -> Conductor:
    """Create generic mock providers. Replace only this registration when adding real adapters."""

    all_data = frozenset(DataClassification)
    profiles = (
        ModelProfile(
            model_id="mock-planner-v1",
            provider_id="mock-local",
            supported_roles=frozenset({Role.STRUCTURE, Role.LOGIC}),
            quality_by_role={Role.STRUCTURE: 0.78, Role.LOGIC: 0.82},
            estimated_cost_units=2,
            estimated_latency_ms=40,
            allowed_data_classifications=all_data,
        ),
        ModelProfile(
            model_id="mock-reviewer-v1",
            provider_id="mock-local",
            supported_roles=frozenset({Role.SAFETY, Role.TONE}),
            quality_by_role={Role.SAFETY: 0.86, Role.TONE: 0.70},
            estimated_cost_units=1,
            estimated_latency_ms=20,
            allowed_data_classifications=all_data,
        ),
    )
    providers = {profile.model_id: MockProvider(profile) for profile in profiles}
    return Conductor(
        governance=GovernanceEngine(),
        router=RoleRouter(profiles),
        providers=providers,
        integrator=ResultIntegrator(),
    )
