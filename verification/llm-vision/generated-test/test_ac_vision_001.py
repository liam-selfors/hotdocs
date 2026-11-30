# hotdocs-criterion: sha256:87023288c8cc761b9a546765bcdd017082c420e58ecb426ec699067c5175bc5e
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
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    monkeypatch.chdir(run_dir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)

    a = png(tmp_path / "a.png")
    b = tmp_path / "b.txt"
    b.write_text("hello")
    big = tmp_path / "big.png"
    big.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 5000000)
    gone = tmp_path / "gone.png"

    log = tmp_path / "backend_calls.log"

    def backend(prompt, images, model):
        with open(log, "a") as fh:
            fh.write(repr((prompt, [str(p) for p in images], model)) + "\n")
        return "pass"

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
        assert field(result, "text") is None
        assert field(result, "backend") is None
        error = field(result, "model_call_error")
        assert error is not None
        assert field(error, "category") == "invalid_request"
        messages.append(field(error, "message"))

    assert messages == [expected for _, expected in cases]
    assert not log.exists() or log.read_text() == ""