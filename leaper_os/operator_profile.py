"""Load a portable, user-owned profile for adapting LLM interaction style."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class OperatorProfile:
    profile_id: str
    version: str
    portable_instruction: str
    operating_principles: tuple[str, ...]

    @classmethod
    def load(cls, path: str | Path) -> "OperatorProfile":
        profile_path = Path(path)
        try:
            payload: Any = json.loads(profile_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError(f"操作プロファイルを読み込めません: {profile_path}: {error}") from error

        if not isinstance(payload, dict):
            raise ValueError("操作プロファイルのトップレベルはJSONオブジェクトである必要があります。")

        profile_id = payload.get("profile_id")
        version = payload.get("version")
        portable_instruction = payload.get("portable_instruction")
        principles = payload.get("operating_principles")
        if not all(isinstance(value, str) and value.strip() for value in (profile_id, version, portable_instruction)):
            raise ValueError("profile_id、version、portable_instruction は空でない文字列で指定してください。")
        if not isinstance(principles, list) or not all(
            isinstance(item, str) and item.strip() for item in principles
        ):
            raise ValueError("operating_principles は空でない文字列の配列で指定してください。")

        return cls(
            profile_id=profile_id,
            version=version,
            portable_instruction=portable_instruction.strip(),
            operating_principles=tuple(item.strip() for item in principles),
        )

    def as_guidance(self) -> tuple[str, ...]:
        """Return user-level guidance; system safety and the current request still take precedence."""
        return (self.portable_instruction, *self.operating_principles)
