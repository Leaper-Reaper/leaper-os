"""Append-only audit events without recording full prompts or output text."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class AuditTrail:
    def __init__(self, audit_id: str | None = None) -> None:
        self.audit_id = audit_id or f"audit-{uuid4().hex[:12]}"
        self._events: list[dict[str, object]] = []
        self._written: dict[Path, int] = {}  # 出力先ごとの書き込み済み件数

    @property
    def events(self) -> tuple[dict[str, object], ...]:
        return tuple(self._events)

    def record(self, event: str, **metadata: object) -> None:
        self._events.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "audit_id": self.audit_id,
                "event": event,
                "metadata": metadata,
            }
        )

    def write_jsonl(self, path: Path) -> Path:
        """Append events to a JSON Lines file. Keep prompt bodies out of metadata."""

        path.parent.mkdir(parents=True, exist_ok=True)
        key = path.resolve()
        start = self._written.get(key, 0) if path.exists() else 0
        with path.open("a", encoding="utf-8") as handle:
            for event in self._events[start:]:
                handle.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
        self._written[key] = len(self._events)
        return path
