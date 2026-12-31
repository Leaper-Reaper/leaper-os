"""APIアダプター。標準ライブラリだけで動く。鍵は環境変数から読み、例外文にも出さない。"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Mapping
from urllib.parse import urlsplit

from ..models import ModelProfile, Task, TaskResult
from .common import build_prompt, to_result

LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # 転送先に鍵を渡さない
    def redirect_request(self, *args, **kwargs):
        return None


def post_json(url: str, headers: dict[str, str], body: dict, timeout: float) -> dict:
    local = urlsplit(url).hostname in LOCAL_HOSTS
    if urlsplit(url).scheme != "https" and not local:
        raise ValueError("外部への接続は https だけです。")
    handlers = [_NoRedirect()]
    if local:
        handlers.append(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "leaper-os/0.1", **headers},
    )
    try:
        with urllib.request.build_opener(*handlers).open(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"APIがHTTP {error.code} を返しました。") from None
    except (urllib.error.URLError, OSError):
        raise RuntimeError("APIに接続できませんでした。") from None
    except ValueError:
        raise RuntimeError("APIの返答を読めませんでした。") from None


class _HTTPProvider:
    def __init__(
        self,
        profile: ModelProfile,
        *,
        base_url: str,
        model: str,
        key_env: str | None = None,
        max_tokens: int = 4096,
        timeout: float = 120,
    ) -> None:
        self.profile = profile
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._key_env = key_env
        self._max_tokens = max_tokens
        self._timeout = timeout

    def _key(self) -> str | None:
        if not self._key_env:
            return None
        key = os.environ.get(self._key_env, "").strip()
        if not key:
            raise RuntimeError(f"環境変数 {self._key_env} が未設定です。")
        return key

    def run(self, task: Task, dependencies: Mapping[str, TaskResult]) -> TaskResult:
        return to_result(self.profile, task, self._ask(build_prompt(task, dependencies)))


class OpenAICompatProvider(_HTTPProvider):
    """OpenAI互換の chat/completions を持つサービス。"""

    def _ask(self, prompt: str) -> str:
        key = self._key()
        data = post_json(
            f"{self._base_url}/chat/completions",
            {"Authorization": f"Bearer {key}"} if key else {},
            {"model": self._model, "messages": [{"role": "user", "content": prompt}]},
            self._timeout,
        )
        try:
            choice = data["choices"][0]
            text = choice["message"]["content"]
            reason = choice.get("finish_reason")
        except (KeyError, IndexError, TypeError):
            raise RuntimeError("APIの返答の形が想定と違います。") from None
        if reason in ("length", "content_filter") or not isinstance(text, str):
            raise RuntimeError("返答が途中で切れたか、本文がありません。")
        return text


class AnthropicProvider(_HTTPProvider):
    """Claude の Messages API。"""

    def _ask(self, prompt: str) -> str:
        data = post_json(
            f"{self._base_url}/messages",
            {"x-api-key": self._key() or "", "anthropic-version": "2023-06-01"},
            {
                "model": self._model,
                "max_tokens": self._max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            },
            self._timeout,
        )
        try:
            if data.get("stop_reason") in ("max_tokens", "refusal"):
                raise RuntimeError("返答が途中で切れたか、拒否されました。")
            return "".join(b["text"] for b in data["content"] if b["type"] == "text")
        except (KeyError, TypeError, AttributeError):
            raise RuntimeError("APIの返答の形が想定と違います。") from None
