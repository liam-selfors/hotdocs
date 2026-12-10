# hotdocs-criterion: sha256:99cf29510c47b0d8ac664a17cb2ac74b20329ca4cc03f87c9bae4b26274688e2
import io
import json
import os
import stat
import urllib.error
import urllib.request

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


ENTRY_FIELDS = ("provider", "available", "reason", "suggested_model", "api_key_env")


class _FakeReply:
    def __init__(self, body):
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, *args, **kwargs):
        return self._body


def _timeout_of(args, kwargs):
    if "timeout" in kwargs:
        return kwargs["timeout"]
    if len(args) >= 3:
        return args[2]
    return None


def _url_of(request):
    if isinstance(request, str):
        return request
    full = getattr(request, "full_url", None)
    if full is not None:
        return full
    return request.get_full_url()


def _by_provider(entries):
    result = {}
    for entry in entries:
        result[field(entry, "provider")] = entry
    return result


def _check_shape(entries):
    entries = list(entries)
    names = [field(e, "provider") for e in entries]
    assert len(names) == len(llm_endpoint.PROVIDERS)
    assert set(names) == set(llm_endpoint.PROVIDERS)
    for entry in entries:
        for name in ENTRY_FIELDS:
            field(entry, name)  # raises if missing
    return _by_provider(entries)


def _write_claude(directory):
    path = directory / "claude"
    path.write_text("#!/bin/sh\nexit 0\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def test_detect_providers_reads_only_given_env_and_probe_failure(tmp_path, monkeypatch):
    calls = []

    def raising_urlopen(*args, **kwargs):
        calls.append((args, kwargs))
        raise urllib.error.URLError(ConnectionRefusedError("refused"))

    monkeypatch.setattr(urllib.request, "urlopen", raising_urlopen)
    # The process environment must not leak in: only the given env counts.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "process-env-key")
    monkeypatch.setenv("GEMINI_API_KEY", "process-env-gemini")

    empty_dir = tmp_path / "nobin"
    empty_dir.mkdir()
    env = {"PATH": str(empty_dir), "OPENAI_API_KEY": "k", "GEMINI_API_KEY": " "}

    entries = llm_endpoint.detect_providers(env=env)
    by_name = _check_shape(entries)

    available = sorted(n for n, e in by_name.items() if field(e, "available"))
    assert available == ["openai"]

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _write_claude(bin_dir)
    env2 = {"PATH": str(bin_dir), "OPENAI_API_KEY": "k", "GEMINI_API_KEY": " "}

    entries2 = llm_endpoint.detect_providers(env=env2)
    by_name2 = _check_shape(entries2)

    available2 = sorted(n for n, e in by_name2.items() if field(e, "available"))
    assert available2 == ["claude-cli", "openai"]


def test_detect_providers_ollama_answering_within_a_second(tmp_path, monkeypatch):
    calls = []

    def answering_urlopen(*args, **kwargs):
        calls.append((args, kwargs))
        return _FakeReply(b'{"models": []}')

    monkeypatch.setattr(urllib.request, "urlopen", answering_urlopen)

    empty_dir = tmp_path / "nobin"
    empty_dir.mkdir()
    env = {"PATH": str(empty_dir)}

    entries = llm_endpoint.detect_providers(env=env)
    by_name = _check_shape(entries)

    assert field(by_name["ollama"], "available")

    probe_calls = [c for c in calls if "/api/tags" in _url_of(c[0][0])]
    assert probe_calls, "the Ollama probe never requested /api/tags"
    for args, kwargs in probe_calls:
        timeout = _timeout_of(args, kwargs)
        assert timeout is not None
        assert 0 < float(timeout) <= 1.5


def test_check_connection_ok_then_auth_failure_no_log_unknown_provider(tmp_path, monkeypatch):
    secret = "sk-test-secret-value-1234567890"
    monkeypatch.setenv("OPENAI_API_KEY", secret)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)

    reply = {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "model": "m",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "ok"},
                "finish_reason": "stop",
            }
        ],
        "output_text": "ok",
        "output": [
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": "ok"}],
            }
        ],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }

    def ok_urlopen(*args, **kwargs):
        return _FakeReply(json.dumps(reply).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", ok_urlopen)
    first = llm_endpoint.check_connection("openai", "m")
    assert field(first, "ok") is True
    assert field(first, "error") is None

    def auth_urlopen(*args, **kwargs):
        request = args[0] if args else kwargs.get("url")
        raise urllib.error.HTTPError(
            _url_of(request),
            401,
            "Unauthorized",
            {},
            io.BytesIO(b'{"error": {"message": "Incorrect API key provided"}}'),
        )

    monkeypatch.setattr(urllib.request, "urlopen", auth_urlopen)
    second = llm_endpoint.check_connection("openai", "m")
    assert field(second, "ok") is False
    error = field(second, "error")
    assert error is not None
    assert field(error, "category") == "auth"
    field(error, "message")
    assert secret not in repr(first)
    assert secret not in repr(second)

    calls_dir = work / ".hotdocs" / "calls"
    assert not calls_dir.exists() or not any(calls_dir.iterdir())

    def unexpected_urlopen(*args, **kwargs):
        raise urllib.error.URLError(ConnectionRefusedError("refused"))

    monkeypatch.setattr(urllib.request, "urlopen", unexpected_urlopen)
    with pytest.raises(ValueError):
        llm_endpoint.check_connection("no-such-provider", "m")