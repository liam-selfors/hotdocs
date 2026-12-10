# hotdocs-criterion: sha256:31f2a61fe7e93ce771db93684e297ca90f796c3edfb744ade6a208c68cc0d717
import email.message
import io
import socket
import urllib.error
import urllib.request

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


HTTP_PROVIDERS = ["anthropic", "openai", "openai-compatible", "gemini", "ollama"]

KEY_ENVS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
}

MODELS = {
    "anthropic": "claude-sonnet-5",
    "openai": "gpt-6-astra",
    "openai-compatible": "test-model",
    "gemini": "gemini-4-argon",
    "ollama": "llama3.2",
}


def _headers():
    return email.message.Message()


def _http_error(request, code, body=b'{"error": {"message": "failure"}}'):
    url = getattr(request, "full_url", None) or str(request)
    return urllib.error.HTTPError(url, code, "error", _headers(), io.BytesIO(body))


class _GarbageResponse:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, *args, **kwargs):
        return b"\xff\xfe<<< this is not a readable reply >>>\x00"

    def close(self):
        pass


def _make_outcome(kind):
    def outcome(request):
        if kind == "401":
            raise _http_error(request, 401)
        if kind == "403":
            raise _http_error(request, 403)
        if kind == "429":
            raise _http_error(request, 429)
        if kind == "408":
            raise _http_error(request, 408)
        if kind == "504":
            raise _http_error(request, 504)
        if kind == "500":
            raise _http_error(request, 500)
        if kind == "socket_timeout":
            raise socket.timeout("timed out")
        if kind == "refused":
            raise urllib.error.URLError(ConnectionRefusedError(61, "Connection refused"))
        if kind == "unreadable":
            return _GarbageResponse()
        raise AssertionError("unknown outcome " + kind)

    return outcome


SCENARIOS = [
    ("401", "auth"),
    ("403", "auth"),
    ("429", "rate_limit"),
    ("408", "timeout"),
    ("504", "timeout"),
    ("500", "network"),
    ("socket_timeout", "timeout"),
    ("refused", "network"),
    ("unreadable", "network"),
]


def _install_recorder(monkeypatch, outcome):
    calls = []

    def recorder(request, *args, **kwargs):
        calls.append((request, args, kwargs))
        if len(calls) > 1:
            raise AssertionError("urlopen called more than once")
        return outcome(request)

    monkeypatch.setattr(urllib.request, "urlopen", recorder)
    return calls


def _setup_provider(monkeypatch, tmp_path, provider, with_key=True):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    for env in KEY_ENVS.values():
        monkeypatch.delenv(env, raising=False)
    if with_key and provider in KEY_ENVS:
        monkeypatch.setenv(KEY_ENVS[provider], "test-key-not-real-0000")
    monkeypatch.chdir(tmp_path)
    base_url = None
    if provider == "openai-compatible":
        base_url = "http://127.0.0.1:9/v1"
    llm_endpoint.save_config(
        tmp_path / "hotdocs.toml",
        provider,
        MODELS[provider],
        base_url=base_url,
    )
    # A bare model name uses the provider hotdocs.toml configures.
    return MODELS[provider]


def _assert_failure(response, category):
    error = field(response, "model_call_error")
    assert error is not None
    assert field(response, "text") is None
    assert field(error, "category") == category


@pytest.mark.parametrize("provider", HTTP_PROVIDERS)
@pytest.mark.parametrize("kind,category", SCENARIOS)
def test_http_failure_is_classified_once_without_raising(
    monkeypatch, tmp_path, provider, kind, category
):
    model = _setup_provider(monkeypatch, tmp_path, provider, with_key=True)
    calls = _install_recorder(monkeypatch, _make_outcome(kind))

    response = llm_endpoint.complete("Say hello.", model)

    _assert_failure(response, category)
    assert len(calls) == 1


@pytest.mark.parametrize("provider", sorted(KEY_ENVS))
def test_missing_key_reports_auth_without_a_call(monkeypatch, tmp_path, provider):
    model = _setup_provider(monkeypatch, tmp_path, provider, with_key=False)

    def outcome(request):
        raise AssertionError("no call expected without a key")

    calls = _install_recorder(monkeypatch, outcome)

    response = llm_endpoint.complete("Say hello.", model)

    _assert_failure(response, "auth")
    assert len(calls) == 0


def test_gemini_400_invalid_api_key_is_auth(monkeypatch, tmp_path):
    model = _setup_provider(monkeypatch, tmp_path, "gemini", with_key=True)
    body = (
        b'{"error": {"code": 400, '
        b'"message": "API key not valid. Please pass a valid API key.", '
        b'"status": "INVALID_ARGUMENT", '
        b'"details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", '
        b'"reason": "API_KEY_INVALID", '
        b'"description": "The API key is not valid."}]}}'
    )

    def outcome(request):
        raise _http_error(request, 400, body)

    calls = _install_recorder(monkeypatch, outcome)

    response = llm_endpoint.complete("Say hello.", model)

    _assert_failure(response, "auth")
    assert len(calls) == 1