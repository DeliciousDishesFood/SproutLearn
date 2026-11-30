"""LLM 流式输出：思考内容不得混进正文。"""

from __future__ import annotations

import json

from app.services.llm.openai_compat import OpenAICompatProvider


class _FakeResponse:
    status_code = 200

    def __init__(self, lines: list[str]) -> None:
        self._lines = lines

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def iter_lines(self):
        return iter(self._lines)


class _FakeClient:
    def __init__(self, lines: list[str]) -> None:
        self.lines = lines

    def stream(self, *args, **kwargs):
        return _FakeResponse(self.lines)


def _sse(delta: dict) -> str:
    return "data: " + json.dumps({"choices": [{"delta": delta}]}, ensure_ascii=False)


class _CaptureClient:
    def __init__(self) -> None:
        self.payload: dict | None = None

    def stream(self, *args, **kwargs):
        self.payload = kwargs.get("json")
        return _FakeResponse(["data: [DONE]"])


def _provider(client, **kwargs) -> OpenAICompatProvider:
    return OpenAICompatProvider(
        name="deepseek",
        base_url="http://example.invalid/v1",
        api_key="k",
        model="deepseek-flash",
        timeout_seconds=5,
        client=client,
        **kwargs,
    )


def test_disable_thinking_sends_flag():
    """思考 token 会挤占 max_tokens，deepseek 通道必须显式关闭思考。"""
    client = _CaptureClient()
    list(_provider(client, disable_thinking=True).chat_stream([{"role": "user", "content": "hi"}]))
    assert client.payload["thinking"] == {"type": "disabled"}


def test_stream_only_yields_content_not_reasoning():
    """DeepSeek 等会额外给 reasoning_content，不能当正文输出。"""
    lines = [
        _sse({"reasoning_content": "The tool results only give question stems..."}),
        _sse({"reasoning_content": "Careful: don't say class average."}),
        _sse({"content": "## 先看整体"}),
        _sse({"content": "你已经做过 3 次练习。"}),
        "data: [DONE]",
    ]
    provider = OpenAICompatProvider(
        name="deepseek",
        base_url="http://example.invalid/v1",
        api_key="k",
        model="deepseek-chat",
        timeout_seconds=5,
        client=_FakeClient(lines),
    )
    text = "".join(provider.chat_stream([{"role": "user", "content": "hi"}]))
    assert "Careful" not in text
    assert "The tool results" not in text
    assert text == "## 先看整体你已经做过 3 次练习。"
