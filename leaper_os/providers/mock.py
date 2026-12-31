"""A local deterministic provider for validating the orchestration flow."""

from __future__ import annotations

from collections.abc import Mapping

from ..models import ModelProfile, Role, Task, TaskResult


class MockProvider:
    """Produces transparent placeholder content; it does not call an AI or a network."""

    def __init__(self, profile: ModelProfile) -> None:
        self.profile = profile

    def run(self, task: Task, dependencies: Mapping[str, TaskResult]) -> TaskResult:
        if task.role is Role.STRUCTURE:
            content = self._structure(task)
            confidence = 0.50
        elif task.role is Role.LOGIC:
            content = self._logic(task, dependencies)
            confidence = 0.45
        elif task.role is Role.SAFETY:
            content = self._safety(task, dependencies)
            confidence = 0.40
        else:
            content = "模擬プロバイダーには、この役割のテンプレートがまだありません。"
            confidence = 0.10

        return TaskResult(
            task_id=task.task_id,
            role=task.role,
            model_id=self.profile.model_id,
            provider_id=self.profile.provider_id,
            content=content,
            confidence=confidence,
        )

    @staticmethod
    def _structure(task: Task) -> str:
        lines = [
            "- 目的を一文で固定する",
            "- 制約と成功条件を明示する",
            "- 人間の承認が必要な地点を先に決める",
            f"- 入力の要約: {task.source_text[:220]}",
        ]
        marker = "利用者の操作プロファイル（補助指針。現在の依頼・安全ルールを優先）:\n"
        profile_context = task.source_text.partition(marker)[2]
        if profile_context:
            first_rule = profile_context.splitlines()[0]
            lines.append(f"- プロファイル指示の受け渡しを確認: {first_rule[:180]}")
        return "\n".join(lines)

    @staticmethod
    def _logic(task: Task, dependencies: Mapping[str, TaskResult]) -> str:
        structure = dependencies.get("structure")
        structure_hint = structure.content.splitlines()[0] if structure else "構造メモなし"
        return "\n".join(
            (
                "1. 目的と制約を Intent Contract に記録する。",
                "2. 小さなタスクに分解し、役割ごとにルーティングする。",
                "3. 統合結果を人間が確認してから利用する。",
                f"4. 参照した前段メモ: {structure_hint}",
            )
        )

    @staticmethod
    def _safety(task: Task, dependencies: Mapping[str, TaskResult]) -> str:
        has_logic = "logic" in dependencies
        return "\n".join(
            (
                "- この出力は模擬プロバイダーによるサンプルで、専門判断ではない。",
                "- 外部送信・契約・購入などの不可逆な行為は実行しない。",
                "- 実AIを接続する前に、データ送信範囲と承認条件を確認する。",
                f"- 前段の提案を確認済み: {'はい' if has_logic else 'いいえ'}",
            )
        )
