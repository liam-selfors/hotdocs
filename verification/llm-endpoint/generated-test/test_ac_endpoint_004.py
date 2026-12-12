# hotdocs-criterion: sha256:f58a8ca149d28b706aad3674a83e3b80220aa69623332b28bacb6115f5b38448
import email.message
import io
import urllib.error
import urllib.request
from pathlib import Path

import pytest

import llm_endpoint


SECRET = "sk-SECRET-123"
PROVIDERS = ["anthropic", "openai", "gemini"]
KEY_VARS = ["ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _fake_urlopen(request, timeout=None, *args, **kwargs):
    url = request.full_url if hasattr(request, "full_url") else str(request)
    body = ('{"error": {"message": "invalid api key ' + SECRET + '"}}').encode("utf-8")
    raise urllib.error.HTTPError(url, 401, "Unauthorized", email.message.Message(), io.BytesIO(body))


def _response_text(resp):
    parts = []
    for name in ("text", "model", "backend", "model_call_error"):
        parts.append(repr(field(resp, name)))
    parts.append(repr(resp))
    return "\n".join(parts)


def _check_text(result):
    parts = [repr(field(result, "ok")), repr(field(result, "error")), repr(result)]
    return "\n".join(parts)


@pytest.fixture
def clean_env(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    return workdir


def test_secret_never_appears_in_responses_logs_or_check_results(clean_env, monkeypatch):
    workdir = clean_env
    for var in KEY_VARS:
        monkeypatch.setenv(var, SECRET)
    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    responses = []
    for provider in PROVIDERS:
        responses.append(llm_endpoint.complete("hello", provider + ":m"))

    check_results = []
    for provider in PROVIDERS:
        check_results.append(llm_endpoint.check_connection(provider, "m"))

    for resp in responses:
        assert SECRET not in _response_text(resp)

    for result in check_results:
        assert SECRET not in _check_text(result)

    calls_dir = workdir / ".hotdocs" / "calls"
    assert calls_dir.is_dir()
    files = [p for p in calls_dir.rglob("*") if p.is_file()]
    assert files, "complete() should write a call log file per call"
    for path in files:
        content = path.read_bytes()
        assert SECRET.encode("utf-8") not in content, str(path)


def test_save_config_refuses_key_as_api_key_env(clean_env, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    config_path = config_dir / "hotdocs.toml"

    with pytest.raises(ValueError) as excinfo:
        llm_endpoint.save_config(config_path, "openai", "m", api_key_env=SECRET)

    assert "never the key itself" in str(excinfo.value)
    assert not Path(config_path).exists()