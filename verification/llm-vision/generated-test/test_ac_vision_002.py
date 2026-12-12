# hotdocs-criterion: sha256:2e2664b1709192713d79fe1379c932c1fa412037fc6bacfc6e22ee463ba2e989
import struct
import urllib.error
import zlib

import pytest

import llm_vision


def png(path, rgb=(220, 30, 30)):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    body = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00" + bytes(rgb))) + chunk(b"IEND", b""))
    path.write_bytes(body)
    return path


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_plain(result):
    if isinstance(result, dict):
        assert set(result.keys()) == {"text", "model", "backend", "model_call_error"}
    return {
        "text": field(result, "text"),
        "model": field(result, "model"),
        "backend": field(result, "backend"),
        "model_call_error": field(result, "model_call_error"),
    }


def error_plain(err):
    assert err is not None
    return {"category": field(err, "category"), "message": field(err, "message")}


@pytest.fixture
def fresh(tmp_path, monkeypatch):
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    a = png(tmp_path / "a.png")
    return a


def test_injected_backend_reply_is_returned_and_called_once_positionally(fresh):
    a = fresh
    calls = []

    def backend(*args, **kwargs):
        calls.append((args, kwargs))
        return "looks fine"

    result = llm_vision.complete_with_images("judge this", [a], "anthropic:m", backend=backend)

    assert as_plain(result) == {
        "text": "looks fine",
        "model": "anthropic:m",
        "backend": "injected",
        "model_call_error": None,
    }
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert kwargs == {}
    assert len(args) == 3
    assert args[0] == "judge this"
    assert list(args[1]) == [a]
    assert args[2] == "anthropic:m"


def test_injected_backend_http_429_is_rate_limit_not_raised(fresh):
    a = fresh
    calls = []

    def backend(prompt, images, model):
        calls.append((prompt, images, model))
        raise urllib.error.HTTPError("https://example.invalid/", 429, "Too Many Requests", {}, None)

    result = llm_vision.complete_with_images("judge this", [a], "anthropic:m", backend=backend)

    plain = as_plain(result)
    assert plain["text"] is None
    assert plain["model"] == "anthropic:m"
    assert error_plain(plain["model_call_error"]) == {
        "category": "rate_limit",
        "message": "rate_limit from injected backend",
    }
    assert len(calls) == 1


def test_injected_backend_timeout_error_is_timeout_not_raised(fresh):
    a = fresh
    calls = []

    def backend(prompt, images, model):
        calls.append((prompt, images, model))
        raise TimeoutError("slow")

    result = llm_vision.complete_with_images("judge this", [a], "anthropic:m", backend=backend)

    plain = as_plain(result)
    assert plain["text"] is None
    assert plain["model"] == "anthropic:m"
    assert error_plain(plain["model_call_error"]) == {
        "category": "timeout",
        "message": "timeout from injected backend",
    }
    assert len(calls) == 1