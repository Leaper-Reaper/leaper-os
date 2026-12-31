"""The orchestration state machine for the Leaper OS skeleton."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from hashlib import sha256
from uuid import uuid4

from .audit import AuditTrail
from .governance import GovernanceEngine
from .integration import ResultIntegrator
from .models import (
    ExecutionPlan,
    GovernanceDecision,
    Intent,
    RunResult,
    RunStatus,
    Role,
    Task,
    TaskResult,
)
from .providers.base import Provider
from .router import RoleRouter, RoutingError


class Conductor:
    """Coordinates planning, routing, integration, governance, and audit evidence."""

    def __init__(
        self,
        governance: GovernanceEngine,
        router: RoleRouter,
        providers: Mapping[str, Provider],
        integrator: ResultIntegrator,
    ) -> None:
        self._governance = governance
        self._router = router
        self._providers = providers
        self._integrator = integrator
        # 承認待ち。メモリ上だけなので、再起動すると消える（＝承認できなくなる）
        self._pending: dict[str, tuple[RunResult, GovernanceDecision, str, AuditTrail]] = {}

    def run(
        self,
        intent: Intent,
        *,
        human_approved: bool = False,
        audit: AuditTrail | None = None,
    ) -> RunResult:
        if human_approved:
            raise ValueError("承認は approve(approval_hash) で行ってください。")
        trail = audit or AuditTrail()
        states = ["Idle", "Intent Parsing", "Governance Pre-check"]
        trail.record(
            "intent_received",
            intent_id=intent.intent_id,
            action_scope=intent.action_scope.value,
            declared_data_classification=intent.data_classification.value,
            operator_profile_id=intent.operator_profile_id,
            operator_profile_version=intent.operator_profile_version,
        )

        preflight = self._governance.preflight(intent)
        trail.record(
            "governance_precheck",
            allowed=preflight.allowed,
            approval_required=preflight.requires_human_approval,
            effective_data_classification=preflight.effective_data_classification.value,
        )
        if not preflight.allowed:
            states += ["Safe Stop", "Return → Idle"]
            return RunResult(
                status=RunStatus.BLOCKED,
                intent_id=intent.intent_id,
                audit_id=trail.audit_id,
                governance=preflight,
                plan=None,
                task_results=(),
                output=None,
                state_history=tuple(states),
            )

        states += ["Task Classification", "Model Selection"]
        plan = self._create_plan(intent)
        trail.record("plan_created", plan_id=plan.plan_id, roles=[task.role.value for task in plan.tasks])

        remaining_budget = intent.budget_units
        results_by_task: dict[str, TaskResult] = {}
        states.append("Dispatch")
        try:
            for task in plan.tasks:
                profile = self._router.select(
                    task,
                    remaining_budget,
                    preflight.effective_data_classification,
                )
                provider = self._providers.get(profile.model_id)
                if provider is None:
                    raise RoutingError(f"{profile.model_id} 用のアダプターが登録されていません。")

                dependency_results = {key: results_by_task[key] for key in task.dependencies}
                trail.record(
                    "task_dispatched",
                    task_id=task.task_id,
                    role=task.role.value,
                    provider_id=profile.provider_id,
                    model_id=profile.model_id,
                    cost_units=profile.estimated_cost_units,
                )
                result = provider.run(task, dependency_results)
                if (result.task_id, result.role, result.model_id, result.provider_id) != (
                    task.task_id, task.role, profile.model_id, profile.provider_id
                ):
                    raise ValueError("provider の返答が割り当てと一致しません。")
                results_by_task[task.task_id] = result
                remaining_budget -= profile.estimated_cost_units
                trail.record(
                    "task_completed",
                    task_id=task.task_id,
                    role=task.role.value,
                    model_id=profile.model_id,
                    remaining_budget=remaining_budget,
                )
            results = tuple(results_by_task[task.task_id] for task in plan.tasks)
            output = self._integrator.integrate(intent, results)
        except Exception as error:
            states += ["Safe Stop", "Return → Idle"]
            event = "routing_failed" if isinstance(error, RoutingError) else "provider_failed"
            trail.record(event, error_type=type(error).__name__)
            blocked = self._blocked_decision(preflight, str(error))
            return RunResult(
                status=RunStatus.FAILED,
                intent_id=intent.intent_id,
                audit_id=trail.audit_id,
                governance=blocked,
                plan=plan,
                task_results=tuple(results_by_task.values()),
                output=None,
                state_history=tuple(states),
            )

        states += ["Aggregation", "Governance Post-check", "Output Formatting"]
        postflight = self._governance.postflight(preflight, output, False)
        objection_count = sum(r.objection is not None for r in results)
        if objection_count:
            postflight = replace(postflight, requires_human_approval=True)
        trail.record(
            "governance_postcheck",
            allowed=postflight.allowed,
            approval_required=postflight.requires_human_approval,
            human_approved=False,
            objection_count=objection_count,
        )

        if not postflight.allowed:
            status = RunStatus.BLOCKED
            released_output = None
        elif postflight.requires_human_approval:
            status = RunStatus.PENDING_HUMAN_APPROVAL
            released_output = output
        else:
            status = RunStatus.COMPLETED
            released_output = output

        states += ["Return → Idle"]
        trail.record("run_finished", status=status.value)
        approval_hash = None
        if status is RunStatus.PENDING_HUMAN_APPROVAL:
            # 末尾の使い捨て値で、同じ内容を再実行しても前の承認は使えない
            payload = [intent.intent_id, intent.action_scope.value, output, uuid4().hex]
            approval_hash = sha256(json.dumps(payload, ensure_ascii=False).encode()).hexdigest()

        result = RunResult(
            status=status,
            intent_id=intent.intent_id,
            audit_id=trail.audit_id,
            governance=postflight,
            plan=plan,
            task_results=results,
            output=released_output,
            state_history=tuple(states),
            approval_hash=approval_hash,
        )
        if approval_hash:
            self._pending[approval_hash] = (result, preflight, output, trail)
        return result

    def approve(self, approval_hash: str) -> RunResult:
        """人が読んだ出力そのものを承認する。provider は呼ばない。"""
        pending = self._pending.pop(approval_hash, None)
        if pending is None:
            raise ValueError("承認待ちが見つからないか、使用済みです。")
        result, preflight, output, trail = pending
        decision = self._governance.postflight(preflight, output, True)
        status = RunStatus.COMPLETED
        if not decision.allowed or decision.requires_human_approval:
            status = RunStatus.BLOCKED
        if status is RunStatus.COMPLETED:
            for r in result.task_results:
                if r.objection is not None:
                    trail.record("objection_overridden", role=r.role.value,
                                 provider_id=r.provider_id, model_id=r.model_id)
        trail.record("approval_used", intent_id=result.intent_id, status=status.value)
        return replace(
            result,
            status=status,
            governance=decision,
            output=output if status is RunStatus.COMPLETED else None,
            approval_hash=None,
        )

    def _create_plan(self, intent: Intent) -> ExecutionPlan:
        source_text = intent.goal
        if intent.constraints:
            source_text += "\n制約: " + " / ".join(intent.constraints)
        if intent.operator_guidance:
            source_text += (
                "\n\n利用者の操作プロファイル（補助指針。現在の依頼・安全ルールを優先）:\n"
                + "\n".join(f"- {item}" for item in intent.operator_guidance)
            )
        return ExecutionPlan(
            plan_id=f"plan-{uuid4().hex[:12]}",
            tasks=(
                Task(
                    task_id="structure",
                    role=Role.STRUCTURE,
                    instruction="目的・制約・成功条件を構造化する。",
                    source_text=source_text,
                ),
                Task(
                    task_id="logic",
                    role=Role.LOGIC,
                    instruction="構造メモを基に、実行可能な提案へ変換する。",
                    source_text=source_text,
                    dependencies=("structure",),
                ),
                Task(
                    task_id="safety",
                    role=Role.SAFETY,
                    instruction="提案のリスク・不確実性・人間確認事項を列挙する。",
                    source_text=source_text,
                    dependencies=("logic",),
                ),
            ),
        )

    @staticmethod
    def _blocked_decision(initial: GovernanceDecision, reason: str) -> GovernanceDecision:
        return GovernanceDecision(
            allowed=False,
            requires_human_approval=initial.requires_human_approval,
            reasons=initial.reasons + (reason,),
            effective_data_classification=initial.effective_data_classification,
        )
