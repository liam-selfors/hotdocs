# hotdocs-criterion: sha256:53ac3cf725cfc193c404d7cf6d3008f76d5a576e9e7411223fca8761e0429d0d
import base64
import json
import os
import stat
import struct
import sys
import zlib

import llm_vision


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def png(path, rgb=(220, 30, 30)):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    body = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00" + bytes(rgb))) + chunk(b"IEND", b""))
    path.write_bytes(body)
    return path


def write_fake_claude(directory, reply):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "claude"
    assistant = {"type": "assistant", "message": {"content": [{"type": "text", "text": reply}]}}
    result = {"type": "result", "subtype": "success", "is_error": False, "result": reply}
    source = (
        "#!" + sys.executable + "\n"
        + "import json, os, sys\n"
        + "here = os.path.dirname(os.path.abspath(__file__))\n"
        + "with open(os.path.join(here, 'argv.json'), 'w') as f:\n"
        + "    f.write(json.dumps(sys.argv))\n"
        + "data = sys.stdin.buffer.read()\n"
        + "with open(os.path.join(here, 'stdin.bin'), 'wb') as f:\n"
        + "    f.write(data)\n"
        + "with open(os.path.join(here, 'env.json'), 'w') as f:\n"
        + "    f.write(json.dumps(os.environ.get('ANTHROPIC_API_KEY')))\n"
        + "sys.stdout.write(" + repr(json.dumps(assistant)) + " + '\\n')\n"
        + "sys.stdout.write(" + repr(json.dumps(result)) + " + '\\n')\n"
        + "sys.stdout.flush()\n"
        + "sys.exit(0)\n"
    )
    path.write_text(source)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def test_ac_vision_006(tmp_path, monkeypatch):
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    images_dir = tmp_path / "images"
    images_dir.mkdir()
    a_png = png(images_dir / "a.png")

    fake_dir = tmp_path / "fake"
    fake = write_fake_claude(fake_dir, "seen")

    result = llm_vision.complete_with_images(
        "judge", [a_png], "claude-cli:opus-x", claude_command=str(fake)
    )

    argv = json.loads((fake_dir / "argv.json").read_text())
    assert argv[1:] == [
        "-p", "--model", "opus-x", "--tools", "",
        "--input-format", "stream-json",
        "--output-format", "stream-json",
        "--verbose", "--safe-mode",
    ]

    stdin = (fake_dir / "stdin.bin").read_bytes().decode("utf-8")
    assert stdin.endswith("\n")
    assert stdin.count("\n") == 1
    expected = {
        "type": "user",
        "message": {
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": base64.b64encode(a_png.read_bytes()).decode("ascii"),
                    },
                },
                {"type": "text", "text": "judge"},
            ],
        },
    }
    assert json.loads(stdin[:-1]) == expected

    assert field(result, "text") == "seen"
    assert field(result, "backend") == "claude-cli"
    assert field(result, "model_call_error") is None