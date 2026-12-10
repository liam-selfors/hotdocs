# hotdocs-criterion: sha256:1209272ae28b5d8f18c744f5c7f3ed67ef97a224366195206936579ecc34d78a
import struct
import zlib
from pathlib import Path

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


def test_ac_vision_001(tmp_path, monkeypatch):
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)

    a = png(tmp_path / "a.png")
    b = tmp_path / "b.txt"
    b.write_text("hello")
    big = tmp_path / "big.png"
    big.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 5000000)
    gone = tmp_path / "gone.png"
    assert not gone.exists()

    log = tmp_path / "backend_calls.log"

    def backend(prompt, images, model):
        with open(log, "a") as fh:
            fh.write("call\n")
        return "should not be returned"

    cases = [
        ([], "no images"),
        ([a] * 9, "at most 8 images, got 9"),
        ([a, gone], "no such image: " + str(gone)),
        ([b], "not a PNG: " + str(b)),
        ([big], "image too large: " + str(big) + " (5000008 bytes, at most 5000000)"),
    ]

    messages = []
    for images, expected in cases:
        result = llm_vision.complete_with_images("p", images, "anthropic:m", backend=backend)
        error = field(result, "model_call_error")
        assert error is not None, (images, result)
        assert field(error, "category") == "invalid_request", result
        assert field(result, "text") is None, result
        assert field(result, "backend") is None, result
        messages.append(field(error, "message"))

    assert messages == [expected for _, expected in cases]
    assert not log.exists() or log.read_text() == ""