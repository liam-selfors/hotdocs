# hotdocs-criterion: sha256:b151d4cb33a0a199dec83955c0a1767376c07a4cc4176331db1178d50bb1487f
import json
import urllib.request

import pytest

import llm_endpoint


ANTHROPIC_KEY = "sk-ant-test-key-anthropic-0001"
OPENAI_KEY = "sk-test-key-openai-0002"
GEMINI_KEY = "gm-test-key-gemini-0003"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class _FakeReply:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")
        self.status = 200
        self.code = 200

    def read(self, *args, **kwargs):
        return self._body

    def getcode(self):
        return 200

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _install_recorder(monkeypatch, payload):
    recorded = []

    def fake_urlopen(request, *args, **kwargs):
        if isinstance(request, str):
            url = request
            method = "GET"
            headers = {}
            data = None
        else:
            url = request.full_url
            method = request.get_method()
            headers = {k.lower(): v for k, v in request.header_items()}
            data = request.data
        if isinstance(data, (bytes, bytearray)):
            data = data.decode("utf-8")
        recorded.append(
            {"method": method, "url": url, "headers": headers, "data": data}
        )
        return _FakeReply(payload)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return recorded


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


ANTHROPIC_REPLY = {
    "id": "msg_01",
    "type": "message",
    "role": "assistant",
    "model": "m",
    "content": [
        {"type": "thinking", "thinking": "let me think", "signature": "sig"},
        {"type": "text", "text": "Hel"},
        {"type": "text", "text": "lo"},
    ],
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "usage": {"input_tokens": 3, "output_tokens": 2},
}

OPENAI_REPLY = {
    "id": "chatcmpl-1",
    "object": "chat.completion",
    "created": 1700000000,
    "model": "m",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "Hello"},
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4},
}

GEMINI_REPLY = {
    "candidates": [
        {
            "content": {
                "role": "model",
                "parts": [
                    {"text": "internal reasoning", "thought": True},
                    {"text": "Hel"},
                    {"text": "lo"},
                ],
            },
            "finishReason": "STOP",
            "index": 0,
        }
    ],
    "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 2},
}

OLLAMA_REPLY = {
    "model": "m",
    "created_at": "2026-01-01T00:00:00Z",
    "message": {"role": "assistant", "content": "Hello"},
    "done": True,
}


def _set_keys(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", ANTHROPIC_KEY)
    monkeypatch.setenv("OPENAI_API_KEY", OPENAI_KEY)
    monkeypatch.setenv("GEMINI_API_KEY", GEMINI_KEY)


@pytest.mark.parametrize("provider", ["anthropic", "openai", "gemini", "ollama"])
def test_provider_wire_format(provider, monkeypatch, clean_env):
    _set_keys(monkeypatch)
    payload = {
        "anthropic": ANTHROPIC_REPLY,
        "openai": OPENAI_REPLY,
        "gemini": GEMINI_REPLY,
        "ollama": OLLAMA_REPLY,
    }[provider]
    recorded = _install_recorder(monkeypatch, payload)

    response = llm_endpoint.complete("say hi", provider + ":m", max_tokens=50)

    assert field(response, "model_call_error") is None
    assert field(response, "backend") == provider
    assert field(response, "model") == provider + ":m"

    assert len(recorded) == 1, recorded
    req = recorded[0]
    assert req["method"] == "POST"
    headers = req["headers"]
    assert req["data"] is not None
    body = json.loads(req["data"])
    assert "say hi" in json.dumps(body)

    if provider == "anthropic":
        assert req["url"] == "https://api.anthropic.com/v1/messages"
        assert headers.get("anthropic-version") == "2023-06-01"
        assert headers.get("x-api-key") == ANTHROPIC_KEY
        assert body["max_tokens"] == 50
        assert body["model"] == "m"
        assert field(response, "text") == "Hello"
    elif provider == "openai":
        assert req["url"] == "https://api.openai.com/v1/chat/completions"
        assert headers.get("authorization") == "Bearer " + OPENAI_KEY
        assert body["max_completion_tokens"] == 50
        assert body["model"] == "m"
        assert field(response, "text") == "Hello"
    elif provider == "gemini":
        assert req["url"] == (
            "https://generativelanguage.googleapis.com/v1beta/models/m:generateContent"
        )
        assert headers.get("x-goog-api-key") == GEMINI_KEY
        assert GEMINI_KEY not in req["url"]
        assert "key=" not in req["url"]
        assert body["generationConfig"]["maxOutputTokens"] == 50
        assert field(response, "text") == "Hello"
        assert "internal reasoning" not in field(response, "text")
    else:
        assert req["url"] == "http://localhost:11434/api/chat"
        assert "authorization" not in headers
        assert body["stream"] is False
        assert body["options"]["num_predict"] == 50
        assert body["model"] == "m"
        assert field(response, "text") == "Hello"


def test_openai_compatible_from_config(monkeypatch, clean_env):
    for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    (clean_env / "hotdocs.toml").write_text(
        "[llm]\n"
        + "provider = " + json.dumps("openai-compatible") + "\n"
        + "model = " + json.dumps("m") + "\n"
        + "base_url = " + json.dumps("http://h:8000/v1") + "\n",
        encoding="utf-8",
    )
    recorded = _install_recorder(monkeypatch, OPENAI_REPLY)

    response = llm_endpoint.complete("say hi", "m", max_tokens=50)

    assert field(response, "model_call_error") is None
    assert field(response, "text") == "Hello"
    assert field(response, "backend") == "openai-compatible"

    assert len(recorded) == 1, recorded
    req = recorded[0]
    assert req["method"] == "POST"
    assert req["url"] == "http://h:8000/v1/chat/completions"
    assert "authorization" not in req["headers"]
    body = json.loads(req["data"])
    assert body["max_tokens"] == 50