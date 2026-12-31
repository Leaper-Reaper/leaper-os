"""Deterministic output integration, kept separate from any provider."""

from __future__ import annotations

from .models import Intent, TaskResult


def _quote(text: str, indent: str = "") -> str:
    """AIの文章は全行を引用にして、本体の見出しと区別する。"""
    return "\n".join(f"{indent}> {line}" for line in text.splitlines() or [""])


class ResultIntegrator:
    def integrate(self, intent: Intent, results: tuple[TaskResult, ...]) -> str:
        by_role = {result.role.value: result for result in results}
        structure = by_role.get("structure")
        logic = by_role.get("logic")
        safety = by_role.get("safety")

        sections = [
            "# Leaper OS - スケルトン実行結果",
            "",
            "## 人間の意図",
            intent.goal,
            "",
            "## 構造メモ",
            _quote(structure.content) if structure else "構造タスクは実行されませんでした。",
            "",
            "## 提案",
            _quote(logic.content) if logic else "提案タスクは実行されませんでした。",
            "",
            "## 安全メモ",
            _quote(safety.content) if safety else "安全レビューは実行されませんでした。",
            "",
            "## 透明性",
        ]
        for result in results:
            sections.append(
                f"- {result.role.value}: {result.provider_id}/{result.model_id}（信頼度の目安: {result.confidence:.2f}）"
            )
        objections = [r for r in results if r.objection is not None]
        if objections:
            sections[1:1] = [f"## 異議あり（{len(objections)}件）"] + [
                f"- {r.role.value}:\n{_quote(r.objection, '  ')}" for r in objections
            ] + [""]
        sections += [
            "",
            "注: これはAPI未接続の模擬プロバイダーによる骨格確認用の出力です。事実確認や専門判断の代わりにはなりません。"
            if all(r.provider_id.startswith("mock") for r in results)
            else "注: これはAIの出力です（信頼度0.00は未測定）。事実確認や専門判断の代わりにはなりません。",
        ]
        if intent.operator_profile_id:
            sections[1:1] = [
                f"適用プロファイル: {intent.operator_profile_id} v{intent.operator_profile_version}",
                "",
            ]
        return "\n".join(sections)
