# hotdocs-criterion: sha256:6a9f5fe26f750989ea2ec5e978f165baf1ec435989a34d330905321932ba28f1
import json
import os
import stat
import struct
import sys
import zlib

import pytest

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


def write_fake(directory, stdout_lines, stderr_lines, exit_code):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "claude"
    source = (
        "#!" + sys.executable + "\n"
        + "import json, os, sys\n"
        + "here = os.path.dirname(os.path.abspath(__file__))\n"
        + "data = sys.stdin.read()\n"
        + "with open(os.path.join(here, 'argv.json'), 'w') as f:\n"
        + "    json.dump(sys.argv, f)\n"
        + "with open(os.path.join(here, 'stdin.txt'), 'w') as f:\n"
        + "    f.write(data)\n"
        + "with open(os.path.join(here, 'env.json'), 'w') as f:\n"
        + "    json.dump(os.environ.get('ANTHROPIC_API_KEY'), f)\n"
        + "for line in " + repr(list(stdout_lines)) + ":\n"
        + "    sys.stdout.write(line + '\\n')\n"
        + "for line in " + repr(list(stderr_lines)) + ":\n"
        + "    sys.stderr.write(line + '\\n')\n"
        + "sys.stdout.flush()\n"
        + "sys.stderr.flush()\n"
        + "sys.exit(" + repr(int(exit_code)) + ")\n"
    )
    path.write_text(source)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def default_fake(directory, reply):
    lines = [
        json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": reply}]}}),
        json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": reply}),
    ]
    return write_fake(directory, lines, [], 0)


def read_argv(fake):
    return json.loads((fake.parent / "argv.json").read_text())


def read_env(fake):
    return json.loads((fake.parent / "env.json").read_text())


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    return work


def test_bare_auth_failure_gets_api_key_hint(tmp_path, workdir, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    image = png(tmp_path / "a.png")
    fake = write_fake(
        tmp_path / "fake",
        [json.dumps({"type": "result", "subtype": "error", "is_error": True, "result": "Invalid API key"})],
        [],
        1,
    )
    response = llm_vision.complete_with_images(
        "p", [image], "claude-cli:opus-x", claude_command=str(fake)
    )
    argv = read_argv(fake)
    assert argv[-1] == "--bare"
    assert field(response, "text") is None
    assert field(response, "model_call_error") == {
        "category": "auth",
        "message": (
            "claude command failed (auth): ANTHROPIC_API_KEY is set, so claude used it "
            "instead of your claude.ai login; unset it, or set auth = \"login\" in "
            "hotdocs.toml's [llm] table"
        ),
    }


def test_login_auth_uses_safe_mode_and_strips_key(tmp_path, workdir, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    (workdir / "hotdocs.toml").write_text(
        "[llm]\n"
        + "provider = \"claude-cli\"\n"
        + "model = \"opus-x\"\n"
        + "auth = \"login\"\n"
    )
    image = png(tmp_path / "a.png")
    fake = default_fake(tmp_path / "fake", "ok")
    response = llm_vision.complete_with_images(
        "p", [image], "opus-x", claude_command=str(fake)
    )
    argv = read_argv(fake)
    assert argv[-1] == "--safe-mode"
    assert read_env(fake) is None
    assert field(response, "model_call_error") is None
    assert field(response, "text") == "ok"


def test_reply_joins_text_blocks_of_assistant_events(tmp_path, workdir, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    image = png(tmp_path / "a.png")
    lines = [
        json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "se"}]}}),
        json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "en"}]}}),
        json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "seen"}),
    ]
    fake = write_fake(tmp_path / "fake", lines, [], 0)
    response = llm_vision.complete_with_images(
        "p", [image], "claude-cli:opus-x", claude_command=str(fake)
    )
    assert (fake.parent / "argv.json").is_file()
    assert field(response, "model_call_error") is None
    assert field(response, "text") == "seen"


def test_stderr_rate_limit_is_classified_and_quoted(tmp_path, workdir, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    image = png(tmp_path / "a.png")
    fake = write_fake(tmp_path / "fake", [], ["rate limit reached"], 2)
    response = llm_vision.complete_with_images(
        "p", [image], "claude-cli:opus-x", claude_command=str(fake)
    )
    assert (fake.parent / "argv.json").is_file()
    assert field(response, "text") is None
    assert field(response, "model_call_error") == {
        "category": "rate_limit",
        "message": "claude command failed (rate_limit): claude said: rate limit reached",
    }