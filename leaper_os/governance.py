"""Deterministic guardrails. This is intentionally a starter policy, not legal advice."""

from __future__ import annotations

from .models import ActionScope, DataClassification, GovernanceDecision, Intent


class GovernanceEngine:
    """Applies non-bypassable checks before and after a model workflow."""

    _SENSITIVE_MARKERS = (
        "パスワード",
        "password",
        "秘密鍵",
        "private key",
        "マイナンバー",
        "個人番号",
    )

    def preflight(self, intent: Intent) -> GovernanceDecision:
        reasons: list[str] = []
        if not intent.goal.strip():
            return GovernanceDecision(
                allowed=False,
                requires_human_approval=False,
                reasons=("目的（goal）が空です。",),
                effective_data_classification=intent.data_classification,
            )

        if intent.budget_units <= 0:
            return GovernanceDecision(
                allowed=False,
                requires_human_approval=False,
                reasons=("予算は1以上で指定してください。",),
                effective_data_classification=intent.data_classification,
            )

        if intent.action_scope is ActionScope.EXTERNAL_ACTION:
            return GovernanceDecision(
                allowed=False,
                requires_human_approval=True,
                reasons=(
                    "このスケルトンは外部アクションを実行しません。",
                    "外部送信・契約・購入などは、専用の権限層と人間承認を実装してから有効化してください。",
                ),
                effective_data_classification=intent.data_classification,
            )

        marker_found = self._contains_sensitive_marker(
            "\n".join((intent.goal, *intent.constraints, *intent.operator_guidance))
        )
        effective_classification = (
            DataClassification.SENSITIVE
            if marker_found
            else intent.data_classification
        )
        approval_required = intent.human_approval_required or marker_found

        if marker_found:
            reasons.append("機密らしい語句を検出したため、データ区分を sensitive に引き上げました。")
        if intent.human_approval_required:
            reasons.append("この意図は人間承認が必要として登録されています。")

        return GovernanceDecision(
            allowed=True,
            requires_human_approval=approval_required,
            reasons=tuple(reasons),
            effective_data_classification=effective_classification,
        )

    def postflight(
        self,
        initial: GovernanceDecision,
        output: str,
        human_approved: bool,
    ) -> GovernanceDecision:
        if not output.strip():
            return GovernanceDecision(
                allowed=False,
                requires_human_approval=initial.requires_human_approval,
                reasons=initial.reasons + ("統合出力が空のため公開しません。",),
                effective_data_classification=initial.effective_data_classification,
            )

        reasons = initial.reasons
        if initial.requires_human_approval and not human_approved:
            reasons += ("最終出力の利用前に、人間の明示的な承認が必要です。",)
        if initial.requires_human_approval and human_approved:
            reasons += ("人間承認が記録されました。",)

        return GovernanceDecision(
            allowed=True,
            requires_human_approval=initial.requires_human_approval and not human_approved,
            reasons=reasons,
            effective_data_classification=initial.effective_data_classification,
        )

    def _contains_sensitive_marker(self, text: str) -> bool:
        lowered = text.lower()
        return any(marker.lower() in lowered for marker in self._SENSITIVE_MARKERS)
