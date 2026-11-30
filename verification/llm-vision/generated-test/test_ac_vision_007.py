# hotdocs-criterion: sha256:630b0f9f1cbb418cc67ec5fbdc249d5c4a797b59faf147c97e954bd392196d0c
import io
import json
import struct
import urllib.error
import urllib.request
import zlib
import email.message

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


def _http_error():
    headers = email.message.Message()
    return urllib.error.HTTPError(
        "https://api.anthropic.com/v1/messages", 401, "Unauthorized", headers, io.BytesIO(b"")
    )


def test_ac_vision_007(tmp_path, tmp_path_factory, monkeypatch):
    run_dir = tmp_path_factory.mktemp("run_dir")
    monkeypatch.chdir(run_dir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")

    a = png(tmp_path / "a.png")

    behaviours = [
        ("raise", _http_error()),
        ("raise", urllib.error.URLError("refused")),
        ("reply", {"unexpected": 1}),
    ]
    calls = []
    state = {"current": None}

    def fake_urlopen(request, *args, **kwargs):
        calls.append(state["current"])
        kind, value = behaviours[state["current"]]
        if kind == "raise":
            raise value
        return _Reply(value)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    expected = [
        {"category": "auth", "message": "auth from anthropic HTTP 401"},
        {"category": "network", "message": "network from anthropic"},
        {"category": "network", "message": "unexpected reply from anthropic"},
    ]

    errors = []
    for index in range(3):
        state["current"] = index
        before = len(calls)
        try:
            response = llm_vision.complete_with_images("p", [a], "anthropic:m")
        except BaseException as exc:  # noqa: BLE001
            raise AssertionError("call " + repr(index) + " raised " + repr(exc))
        assert len(calls) - before == 1, "urlopen not called exactly once for call " + repr(index)
        error = field(response, "model_call_error")
        assert error is not None
        errors.append({"category": field(error, "category"), "message": field(error, "message")})

    assert errors == expected
    assert calls == [0, 1, 2]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.png"]