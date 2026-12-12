# hotdocs-criterion: sha256:fe457397a0b8a98503a25a1c6962ec6ed343a495e0539396c2f35d8b99923953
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


def test_ac_vision_003(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    images_dir = tmp_path / "images"
    images_dir.mkdir()
    a = png(images_dir / "a.png")

    calls = []

    class _Reply:
        def __init__(self, data):
            self._data = data

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return self._data

    def fake_urlopen(request, timeout=None, *args, **kwargs):
        calls.append(request)
        return _Reply(b'{"content": [{"type": "text", "text": "x"}]}')

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    first = llm_vision.complete_with_images("p", [a], "ollama:llama3.2")
    second = llm_vision.complete_with_images("p", [a], "anthropic:m")

    assert field(first, "model_call_error") == {
        "category": "unsupported",
        "message": "images are not supported for provider ollama",
    }
    assert field(second, "model_call_error") == {
        "category": "auth",
        "message": "ANTHROPIC_API_KEY is not set",
    }
    assert calls == []