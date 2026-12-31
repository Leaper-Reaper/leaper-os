"""コピペ中継。APIがないサービスや、無料のチャット画面で使う。"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from ..models import ModelProfile, Task, TaskResult
from .common import build_prompt, to_result

END = "END"


class ManualProvider:
    def __init__(
        self,
        profile: ModelProfile,
        read: Callable[[], str] = input,
        write: Callable[[str], None] = print,
    ) -> None:
        self.profile = profile
        self._read = read
        self._write = write

    def run(self, task: Task, dependencies: Mapping[str, TaskResult]) -> TaskResult:
        self._write(f"\n===== {self.profile.provider_id} に貼る文章（ここから） =====")
        self._write(build_prompt(task, dependencies))
        self._write(f"===== ここまで。返答を貼り、最後に {END} だけの行を入れる =====")
        lines: list[str] = []
        while (line := self._read()).strip() != END:
            lines.append(line)
        return to_result(self.profile, task, "\n".join(lines))
