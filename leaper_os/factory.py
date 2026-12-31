"""設定ファイル（JSON）から Conductor を組み立てる。"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

from .conductor import Conductor
from .governance import GovernanceEngine
from .integration import ResultIntegrator
from .models import DataClassification, ModelProfile, Role
from .providers.http import LOCAL_HOSTS, AnthropicProvider, OpenAICompatProvider
from .providers.manual import ManualProvider
from .router import RoleRouter

PRESETS = {
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY"),
    "grok": ("https://api.x.ai/v1", "XAI_API_KEY"),
    "claude": ("https://api.anthropic.com/v1", "ANTHROPIC_API_KEY"),
    "ollama": ("http://localhost:11434/v1", None),
}
ROLES = (Role.STRUCTURE, Role.LOGIC, Role.SAFETY)


def create_conductor(path: str | Path) -> Conductor:
    config = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    profiles, providers = [], {}
    for role in ROLES:
        if role.value not in config:
            raise ValueError(f"設定に {role.value} がありません。")
        item = config[role.value]
        service = item["service"]
        base_url, key_env = PRESETS.get(service, (None, None))
        base_url = item.get("base_url", base_url)
        # 鍵の名前を引き継ぐのは、接続先が既定のままのときだけ
        if "base_url" in item:
            key_env = None
        key_env = item.get("key_env", key_env)
        local = base_url is not None and urlsplit(base_url).hostname in LOCAL_HOSTS
        default = [c.value for c in DataClassification] if local else ["public", "internal"]
        profile = ModelProfile(
            model_id=f"{role.value}:{service}",
            provider_id=service,
            supported_roles=frozenset({role}),
            quality_by_role={role: 0.8},
            estimated_cost_units=1,
            estimated_latency_ms=1,
            allowed_data_classifications=frozenset(
                DataClassification(c) for c in item.get("allow", default)
            ),
        )
        profiles.append(profile)
        if service == "manual" or item.get("manual"):
            providers[profile.model_id] = ManualProvider(profile)
            continue
        if not base_url or not item.get("model"):
            raise ValueError(f"{role.value}: base_url と model を指定してください。")
        cls = AnthropicProvider if service == "claude" else OpenAICompatProvider
        providers[profile.model_id] = cls(profile, base_url=base_url, model=item["model"], key_env=key_env)
    return Conductor(GovernanceEngine(), RoleRouter(profiles), providers, ResultIntegrator())
