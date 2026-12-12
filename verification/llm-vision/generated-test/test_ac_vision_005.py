# hotdocs-criterion: sha256:09d535ceed26acdc5d51157f1ce7c07fd7b84cc0526a31f341ea247501d921fc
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

    def __exit__(self, *exc):
        return False

    def read(self, *args, **kwargs):
        return self._data


def test_ac_vision_005_openai_request_and_reply(tmp_path, monkeypatch):
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "k")

    image_dir = tmp_path / "images"
    image_dir.mkdir()
    a_png = png(image_dir / "a.png")
    expected_b64 = base64.b64encode(a_png.read_bytes()).decode("ascii")

    calls = []

    def fake_urlopen(request, *args, **kwargs):
        headers = {k.lower(): v for k, v in request.header_items()}
        data = request.data
        if isinstance(data, (bytes, bytearray)):
            body = json.loads(bytes(data).decode("utf-8"))
        else:
            body = json.loads(data)
        calls.append({
            "url": request.full_url,
            "method": request.get_method(),
            "headers": headers,
            "body": body,
        })
        return _Reply({"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    result = llm_vision.complete_with_images("judge", [a_png], "openai:gpt-x")

    assert len(calls) == 1
    call = calls[0]
    assert call["url"] == "https://api.openai.com/v1/chat/completions"
    assert call["method"] == "POST"
    assert call["headers"].get("authorization") == "Bearer k"
    assert call["headers"].get("content-type") == "application/json"
    assert call["body"] == {
        "model": "gpt-x",
        "max_completion_tokens": 4096,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64," + expected_b64},
                    },
                    {"type": "text", "text": "judge"},
                ],
            }
        ],
    }

    expected = {
        "text": "ok",
        "model": "openai:gpt-x",
        "backend": "openai",
        "model_call_error": None,
    }
    if isinstance(result, dict):
        assert result == expected
    else:
        for name, value in expected.items():
            assert field(result, name) == value