# hotdocs-criterion: sha256:0c78aea7b9bee90dcc78c43d2d5cfd345c0584805876bd29c85b2a46efa7d1b4
import struct
import zlib
import urllib.request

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


def test_ac_vision_003_unsupported_provider_and_missing_key_make_no_request(tmp_path, monkeypatch):
    images_dir = tmp_path / "images"
    images_dir.mkdir()
    a = png(images_dir / "a.png")

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    monkeypatch.chdir(run_dir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    calls = []

    def fake_urlopen(request, timeout=None, *args, **kwargs):
        calls.append(request)
        raise AssertionError("urlopen must not be called")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    first = llm_vision.complete_with_images("p", [a], "ollama:llama3.2")
    second = llm_vision.complete_with_images("p", [a], "anthropic:m")

    first_error = field(first, "model_call_error")
    second_error = field(second, "model_call_error")

    assert first_error is not None
    assert field(first_error, "category") == "unsupported"
    assert field(first_error, "message") == "images are not supported for provider ollama"

    assert second_error is not None
    assert field(second_error, "category") == "auth"
    assert field(second_error, "message") == "ANTHROPIC_API_KEY is not set"

    assert calls == []