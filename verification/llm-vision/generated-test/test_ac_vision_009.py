# hotdocs-criterion: sha256:d6810a138b26197df5cca09ba6a0518fd448fbb44fb03264b38edbd6d04902b6
import io
import socket
import struct
import urllib.error
import urllib.request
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


def _http_error(url, code):
    return urllib.error.HTTPError(url, code, "error", {}, io.BytesIO(b""))


def test_ac_vision_009_http_failures_classified(tmp_path, monkeypatch):
    images_dir = tmp_path / "images"
    images_dir.mkdir()
    a = png(images_dir / "a.png")

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    monkeypatch.chdir(run_dir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")

    scripted = [
        lambda url: _http_error(url, 504),
        lambda url: _http_error(url, 408),
        lambda url: socket.timeout(),
        lambda url: _http_error(url, 429),
    ]
    calls = []
    current = {"index": 0}

    def fake_urlopen(request, timeout=None, *args, **kwargs):
        url = request.full_url if hasattr(request, "full_url") else str(request)
        calls.append((current["index"], url))
        raise scripted[current["index"]](url)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    errors = []
    for i in range(len(scripted)):
        current["index"] = i
        response = llm_vision.complete_with_images("p", [a], "anthropic:m")
        assert field(response, "text") is None
        err = field(response, "model_call_error")
        assert err is not None
        errors.append({"category": field(err, "category"), "message": field(err, "message")})

    assert errors == [
        {"category": "timeout", "message": "timeout from anthropic HTTP 504"},
        {"category": "timeout", "message": "timeout from anthropic HTTP 408"},
        {"category": "timeout", "message": "timeout from anthropic"},
        {"category": "rate_limit", "message": "rate_limit from anthropic HTTP 429"},
    ]
    # each call made exactly one request
    assert [c[0] for c in calls] == [0, 1, 2, 3]