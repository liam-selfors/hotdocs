# hotdocs-criterion: sha256:a6e1d66baec472e6881662e582ebfa54f655b712e6794a8e597c9f26ee73287c
import struct
import urllib.error
import zlib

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


def _fresh(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    images_dir = tmp_path / "images"
    images_dir.mkdir()
    return png(images_dir / "a.png")


def test_injected_backend_reply_returned_and_called_once(tmp_path, monkeypatch):
    a = _fresh(tmp_path, monkeypatch)
    calls = []

    def backend(*args, **kwargs):
        calls.append((args, kwargs))
        return "looks fine"

    result = llm_vision.complete_with_images("judge this", [a], "anthropic:m", backend=backend)

    assert isinstance(result, dict)
    assert result == {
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


def test_injected_backend_http_429_is_rate_limit(tmp_path, monkeypatch):
    a = _fresh(tmp_path, monkeypatch)

    def backend(prompt, images, model):
        raise urllib.error.HTTPError("https://example.invalid/", 429, "Too Many Requests", {}, None)

    result = llm_vision.complete_with_images("judge this", [a], "anthropic:m", backend=backend)

    assert field(result, "model_call_error") == {
        "category": "rate_limit",
        "message": "rate_limit from injected backend",
    }
    assert field(result, "text") is None
    assert field(result, "model") == "anthropic:m"


def test_injected_backend_timeout_error_is_timeout(tmp_path, monkeypatch):
    a = _fresh(tmp_path, monkeypatch)

    def backend(prompt, images, model):
        raise TimeoutError("took too long")

    result = llm_vision.complete_with_images("judge this", [a], "anthropic:m", backend=backend)

    assert field(result, "model_call_error") == {
        "category": "timeout",
        "message": "timeout from injected backend",
    }
    assert field(result, "text") is None
    assert field(result, "model") == "anthropic:m"