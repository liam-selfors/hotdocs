# hotdocs-criterion: sha256:47fd2929618ee0f468ee6f8d522cb747d43e7c054b47ae1cc1a2780b1e31bb9e
import base64
import json
import struct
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


class _Reply:
    def __init__(self, document):
        self._data = json.dumps(document).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self, *args, **kwargs):
        return self._data


def test_ac_vision_004(tmp_path, monkeypatch):
    img_dir = tmp_path / "images"
    img_dir.mkdir()
    a = png(img_dir / "a.png")
    b = png(img_dir / "b.png", rgb=(10, 200, 10))

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    monkeypatch.chdir(run_dir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")

    calls = []
    reply_doc = {
        "content": [
            {"type": "text", "text": "pa"},
            {"type": "tool_use"},
            {"type": "text", "text": "ss"},
        ]
    }

    def fake_urlopen(request, *args, **kwargs):
        headers = {k.lower(): v for k, v in request.header_items()}
        data = request.data
        if isinstance(data, bytes):
            data = data.decode("utf-8")
        calls.append({
            "url": request.full_url,
            "headers": headers,
            "body": json.loads(data),
        })
        return _Reply(reply_doc)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    result = llm_vision.complete_with_images("judge", [a, b], "anthropic:m")

    assert len(calls) == 1
    call = calls[0]
    assert call["url"] == "https://api.anthropic.com/v1/messages"
    assert call["headers"].get("x-api-key") == "k"
    assert call["headers"].get("anthropic-version") == "2023-06-01"
    assert call["headers"].get("content-type") == "application/json"

    a_b64 = base64.b64encode(a.read_bytes()).decode("ascii")
    b_b64 = base64.b64encode(b.read_bytes()).decode("ascii")
    expected_body = {
        "model": "m",
        "max_tokens": 4096,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": a_b64}},
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b_b64}},
                    {"type": "text", "text": "judge"},
                ],
            }
        ],
    }
    assert call["body"] == expected_body

    assert field(result, "text") == "pass"
    assert field(result, "backend") == "anthropic"