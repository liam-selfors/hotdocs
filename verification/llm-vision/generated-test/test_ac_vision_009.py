# hotdocs-criterion: sha256:865ebaa09725209a1ff1e5856cc5d40b6284f26085214b1d28f10b5d9b90f865
import io
import socket
import struct
import urllib.error
import urllib.request
import zlib
from email.message import Message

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


def _http_error(code):
    return urllib.error.HTTPError(
        "https://api.anthropic.com/v1/messages",
        code,
        "error " + str(code),
        Message(),
        io.BytesIO(b"{}"),
    )


def test_ac_vision_009_http_failures_classified(tmp_path, monkeypatch):
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")

    image = png(tmp_path / "a.png")

    scripted = [
        _http_error(504),
        _http_error(408),
        socket.timeout(),
        _http_error(429),
    ]
    state = {"index": 0}

    def fake_urlopen(request, *args, **kwargs):
        exc = scripted[state["index"]]
        state["index"] += 1
        raise exc

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    expected = [
        {"category": "timeout", "message": "timeout from anthropic HTTP 504"},
        {"category": "timeout", "message": "timeout from anthropic HTTP 408"},
        {"category": "timeout", "message": "timeout from anthropic"},
        {"category": "rate_limit", "message": "rate_limit from anthropic HTTP 429"},
    ]

    actual = []
    for _ in expected:
        response = llm_vision.complete_with_images("p", [image], "anthropic:m")
        assert field(response, "text") is None
        error = field(response, "model_call_error")
        assert error is not None
        actual.append({
            "category": field(error, "category"),
            "message": field(error, "message"),
        })

    assert actual == expected