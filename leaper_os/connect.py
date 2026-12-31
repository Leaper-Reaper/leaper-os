"""python -m leaper_os.connect providers.json "やりたいこと" """

from __future__ import annotations

import sys
from pathlib import Path

from .audit import AuditTrail
from .factory import create_conductor
from .models import Intent, RunStatus


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    conductor, audit = create_conductor(sys.argv[1]), AuditTrail()
    result = conductor.run(Intent(goal=sys.argv[2]), audit=audit)
    if result.output:
        print("\n" + result.output)
    print(f"\n状態: {result.status.value}")
    if result.status in (RunStatus.BLOCKED, RunStatus.FAILED):
        print("\n".join(result.governance.reasons))
    elif result.status is RunStatus.PENDING_HUMAN_APPROVAL:
        code = result.approval_hash[:8]
        if input(f"読んで承認するなら {code} と入力（それ以外は承認しない）: ").strip() == code:
            print(f"状態: {conductor.approve(result.approval_hash).status.value}")
        else:
            print("承認しませんでした。")
    audit.write_jsonl(Path("logs/audit.jsonl"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
