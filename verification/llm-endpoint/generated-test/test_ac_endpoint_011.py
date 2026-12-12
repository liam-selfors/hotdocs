# hotdocs-criterion: sha256:05ee1c6c47c8fa364598a776c4e5b40f61f368859aea43ff5770792550f0bd5f
import json
import urllib.request

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture
def fresh_dir(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    return work


def test_ollama_prefix_versus_bare_ollama_tag():
    provider, model = llm_endpoint.parse_model("ollama:llama3.1:8b")
    assert provider == "ollama"
    assert model == "llama3.1:8b"

    provider, model = llm_endpoint.parse_model("llama3.1:8b")
    assert provider is None
    assert model == "llama3.1:8b"


def test_bare_name_uses_configured_provider_and_prefix_uses_its_defaults(fresh_dir):
    toml_path = fresh_dir / "hotdocs.toml"
    toml_path.write_text(
        "[llm]\n"
        "provider = " + json.dumps("openai") + "\n"
        "model = " + json.dumps("gpt-6-astra") + "\n"
        "api_key_env = " + json.dumps("MY_KEY") + "\n"
        "timeout_seconds = 400\n"
    )
    config = llm_endpoint.load_config(toml_path)
    assert config is not None

    bare = llm_endpoint.resolve_provider("gpt-6-astra", config)
    assert field(bare, "provider") == "openai"
    assert field(bare, "model") == "gpt-6-astra"
    assert field(bare, "api_key_env") == "MY_KEY"
    assert field(bare, "timeout_seconds") == 400

    gem = llm_endpoint.resolve_provider("gemini:gemini-4-argon", config)
    assert field(gem, "provider") == "gemini"
    assert field(gem, "model") == "gemini-4-argon"
    assert field(gem, "base_url") == "https://generativelanguage.googleapis.com"
    assert field(gem, "api_key_env") == "GEMINI_API_KEY"
    assert field(gem, "timeout_seconds") == llm_endpoint.DEFAULT_TIMEOUT_SECONDS
    assert field(gem, "timeout_seconds") == 600


class _FakeReply:
    def __init__(self, payload):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._payload


def test_provider_gets_stripped_model_but_response_keeps_identifier(fresh_dir, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-real")
    recorded = []

    reply = {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-sonnet-5-5",
        "content": [{"type": "text", "text": "hello"}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }

    def recorder(request, *args, **kwargs):
        recorded.append(request)
        return _FakeReply(json.dumps(reply).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", recorder)

    response = llm_endpoint.complete("hi", "anthropic:claude-sonnet-5-5")

    assert len(recorded) >= 1
    request = recorded[-1]
    data = request.data if hasattr(request, "data") else None
    assert data is not None
    if isinstance(data, (bytes, bytearray)):
        data = data.decode("utf-8")
    body = json.loads(data)
    assert body["model"] == "claude-sonnet-5-5"

    assert field(response, "model") == "anthropic:claude-sonnet-5-5"
    assert field(response, "backend") == "anthropic"
    assert field(response, "model_call_error") is None
    assert field(response, "text") == "hello"


def test_injected_backend_receives_identifier_unchanged(fresh_dir, tmp_path):
    log = tmp_path / "backend.log"

    def backend(prompt, model, **params):
        with open(log, "a") as fh:
            fh.write(model + "\n")
        return {
            "text": "ok",
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    response = llm_endpoint.complete("hi", "anthropic:claude-sonnet-5-5", backend=backend)

    lines = log.read_text().splitlines()
    assert lines == ["anthropic:claude-sonnet-5-5"]
    assert field(response, "model") == "anthropic:claude-sonnet-5-5"