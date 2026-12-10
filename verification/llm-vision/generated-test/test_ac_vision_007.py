# hotdocs-criterion: sha256:05bbdf50d016329e4c4f08a3203e1172594e36ef61d18f8bfadfeff593d60fd7
import io
import json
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


class _Reply:
    def __init__(self, document):
        self._data = json.dumps(document).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, *args):
        return self._data


def _http_401():
    return urllib.error.HTTPError(
        "https://api.anthropic.com/v1/messages", 401, "Unauthorized", Message(), io.BytesIO(b"")
    )


def test_ac_vision_007_http_failures_returned_not_raised(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    a = png(tmp_path / "a.png")

    scripts = [
        ("raise", _http_401),
        ("raise", lambda: urllib.error.URLError("refused")),
        ("reply", {"unexpected": 1}),
    ]
    state = {"script": None, "calls": 0}

    def fake_urlopen(request, timeout=None, *args, **kwargs):
        state["calls"] += 1
        kind, payload = state["script"]
        if kind == "raise":
            raise payload()
        return _Reply(payload)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    errors = []
    for script in scripts:
        state["script"] = script
        state["calls"] = 0
        try:
            response = llm_vision.complete_with_images("p", [a], "anthropic:m")
        except Exception as exc:  # noqa: BLE001
            raise AssertionError("complete_with_images raised: " + repr(exc))
        assert state["calls"] == 1
        assert field(response, "text") is None
        assert field(response, "model") == "anthropic:m"
        error = field(response, "model_call_error")
        assert error is not None
        errors.append({"category": field(error, "category"), "message": field(error, "message")})

    assert errors == [
        {"category": "auth", "message": "auth from anthropic HTTP 401"},
        {"category": "network", "message": "network from anthropic"},
        {"category": "network", "message": "unexpected reply from anthropic"},
    ]

    remaining = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*"))
    assert remaining == ["a.png"]