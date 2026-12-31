"""Small, explicit data contracts shared by every Leaper OS component."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping
from uuid import uuid4


class Role(str, Enum):
    STRUCTURE = "structure"
    LOGIC = "logic"
    SAFETY = "safety"
    TONE = "tone"
    INTEGRATION = "integration"


class DataClassification(str, Enum):
    PUBLIC = "public"
    INTERNAL = "internal"
    SENSITIVE = "sensitive"


class ActionScope(str, Enum):
    ADVICE = "advice"
    DRAFT = "draft"
    EXTERNAL_ACTION = "external_action"


class RunStatus(str, Enum):
    COMPLETED = "completed"
    PENDING_HUMAN_APPROVAL = "pending_human_approval"
    BLOCKED = "blocked"
    FAILED = "failed"


@dataclass(frozen=True)
class Intent:
    """The human-owned contract that the rest of the system must respect."""

    goal: str
    constraints: tuple[str, ...] = ()
    success_criteria: tuple[str, ...] = ()
    data_classification: DataClassification = DataClassification.INTERNAL
    action_scope: ActionScope = ActionScope.DRAFT
    human_approval_required: bool = False
    budget_units: int = 12
    operator_profile_id: str | None = None
    operator_profile_version: str | None = None
    operator_guidance: tuple[str, ...] = ()
    intent_id: str = field(default_factory=lambda: f"intent-{uuid4().hex[:12]}")


@dataclass(frozen=True)
class Task:
    task_id: str
    role: Role
    instruction: str
    source_text: str
    dependencies: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExecutionPlan:
    plan_id: str
    tasks: tuple[Task, ...]


@dataclass(frozen=True)
class ModelProfile:
    """A provider-neutral record used by the router; it contains no API secret."""

    model_id: str
    provider_id: str
    supported_roles: frozenset[Role]
    quality_by_role: Mapping[Role, float]
    estimated_cost_units: int
    estimated_latency_ms: int
    allowed_data_classifications: frozenset[DataClassification]
    available: bool = True


@dataclass(frozen=True)
class TaskResult:
    task_id: str
    role: Role
    model_id: str
    provider_id: str
    content: str
    confidence: float
    objection: str | None = None  # 止める理由。承認や実行はできない


@dataclass(frozen=True)
class GovernanceDecision:
    allowed: bool
    requires_human_approval: bool
    reasons: tuple[str, ...]
    effective_data_classification: DataClassification


@dataclass(frozen=True)
class RunResult:
    status: RunStatus
    intent_id: str
    audit_id: str
    governance: GovernanceDecision
    plan: ExecutionPlan | None
    task_results: tuple[TaskResult, ...]
    output: str | None
    state_history: tuple[str, ...]
    approval_hash: str | None = None
