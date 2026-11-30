# hotdocs-criterion: sha256:bdf39086c0a38d962d6bc6cae62a7cd5b1d87348c4af07441563697bca90693a
import json
import os
import stat
import struct
import sys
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


def assistant_line(text):
    return json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}})


def success_line(text):
    return json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": text})


def make_fake(directory, stdout_lines, stderr_lines, exit_code):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "claude"
    source = (
        "#!" + sys.executable + "\n"
        "import json, os, sys\n"
        "d = os.path.dirname(os.path.abspath(__file__))\n"
        "with open(os.path.join(d, 'argv.json'), 'w') as f:\n"
        "    f.write(json.dumps(sys.argv))\n"
        "data = sys.stdin.read()\n"
        "with open(os.path.join(d, 'stdin.txt'), 'w') as f:\n"
        "    f.write(data)\n"
        "with open(os.path.join(d, 'env.json'), 'w') as f:\n"
        "    f.write(json.dumps(os.environ.get('ANTHROPIC_API_KEY')))\n"
        "for line in " + repr(list(stdout_lines)) + ":\n"
        "    sys.stdout.write(line + '\\n')\n"
        "sys.stdout.flush()\n"
        "for line in " + repr(list(stderr_lines)) + ":\n"
        "    sys.stderr.write(line + '\\n')\n"
        "sys.stderr.flush()\n"
        "sys.exit(" + repr(int(exit_code)) + ")\n"
    )
    path.write_text(source)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def default_fake(directory, reply):
    return make_fake(directory, [assistant_line(reply), success_line(reply)], [], 0)


def read_argv(fake):
    return json.loads((fake.parent / "argv.json").read_text())


def read_env(fake):
    return json.loads((fake.parent / "env.json").read_text())


def setup(tmp_path, monkeypatch):
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    images = tmp_path / "images"
    images.mkdir()
    a = png(images / "a.png")
    return cwd, a


def test_bare_auth_failure_message(tmp_path, monkeypatch):
    _, a = setup(tmp_path, monkeypatch)
    fake = make_fake(
        tmp_path / "fake",
        [json.dumps({"type": "result", "subtype": "error", "is_error": True, "result": "Invalid API key"})],
        [],
        1,
    )
    resp = llm_vision.complete_with_images("p", [a], "claude-cli:opus-x", claude_command=str(fake))
    argv = read_argv(fake)
    assert argv[-1] == "--bare"
    assert field(resp, "text") is None
    assert field(resp, "model_call_error") == {
        "category": "auth",
        "message": "claude command failed (auth): ANTHROPIC_API_KEY is set, so claude used it instead of your claude.ai login; unset it, or set auth = \"login\" in hotdocs.toml's [llm] table",
    }


def test_login_auth_from_config(tmp_path, monkeypatch):
    cwd, a = setup(tmp_path, monkeypatch)
    (cwd / "hotdocs.toml").write_text(
        "[llm]\n"
        "provider = \"claude-cli\"\n"
        "model = \"opus-x\"\n"
        "auth = \"login\"\n"
    )
    fake = default_fake(tmp_path / "fake", "ok")
    resp = llm_vision.complete_with_images("p", [a], "opus-x", claude_command=str(fake))
    argv = read_argv(fake)
    assert argv[-1] == "--safe-mode"
    assert read_env(fake) is None
    assert field(resp, "model_call_error") is None
    assert field(resp, "text") == "ok"


def test_text_blocks_joined(tmp_path, monkeypatch):
    _, a = setup(tmp_path, monkeypatch)
    fake = make_fake(
        tmp_path / "fake",
        [assistant_line("se"), assistant_line("en"), success_line("seen")],
        [],
        0,
    )
    resp = llm_vision.complete_with_images("p", [a], "claude-cli:opus-x", claude_command=str(fake))
    assert field(resp, "model_call_error") is None
    assert field(resp, "text") == "seen"


def test_rate_limit_from_stderr(tmp_path, monkeypatch):
    _, a = setup(tmp_path, monkeypatch)
    fake = make_fake(tmp_path / "fake", [], ["rate limit reached"], 2)
    resp = llm_vision.complete_with_images("p", [a], "claude-cli:opus-x", claude_command=str(fake))
    assert field(resp, "text") is None
    assert field(resp, "model_call_error") == {
        "category": "rate_limit",
        "message": "claude command failed (rate_limit)",
    }