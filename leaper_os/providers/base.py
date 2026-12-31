"""The only interface a real AI provider needs to implement."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from ..models import ModelProfile, Task, TaskResult


class Provider(Protocol):
    profile: ModelProfile

    def run(self, task: Task, dependencies: Mapping[str, TaskResult]) -> TaskResult:
        """Return a result for one role-based task without exposing provider details upstream."""
        ...
