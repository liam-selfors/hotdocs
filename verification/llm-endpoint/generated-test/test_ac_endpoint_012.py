# hotdocs-criterion: sha256:5331c95150150bfc705900130023b70759d9bc43c64602d94ae5771ac42d1556
import json
import os
import stat
import sys

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


STREAM_PREFIX = [
    {"type": "system"},
    {"type": "assistant", "message": {"content": [{"type": "text", "text": "ab"}]}},
    {
        "type": "assistant",
        "message": {"content": [{"type": "thinking"}, {"type": "text", "text": "cd"}]},
    },
]


def stream_stdout(result_is_error):
    events = list(STREAM_PREFIX) + [{"type": "result", "is_error": result_is_error}]
    return "".join(json.dumps(e) + "\n" for e in events)


def install_recorder(tmp_path, monkeypatch, stdout_text, exit_code=0):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_path = tmp_path / "recorded_args.log"
    work_dir = tmp_path / "work"
    work_dir.mkdir()

    source = (
        "#!" + sys.executable + "\n"
        + "import json\n"
        + "import sys\n"
        + "sys.stdin.read()\n"
        + "with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        + "    f.write(json.dumps(sys.argv[1:]) + " + repr("\n") + ")\n"
        + "sys.stdout.write(" + repr(stdout_text) + ")\n"
        + "sys.stdout.flush()\n"
        + "sys.exit(" + repr(exit_code) + ")\n"
    )
    script = bin_dir / "claude"
    script.write_text(source)
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.chdir(work_dir)
    return log_path


def recorded_calls(log_path):
    assert log_path.is_file(), "the claude recorder was never run"
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_stream_json_reply_joins_text_blocks(tmp_path, monkeypatch):
    log_path = install_recorder(tmp_path, monkeypatch, stream_stdout(False), 0)

    response = llm_endpoint.complete("hi", "claude-sonnet-5")

    assert field(response, "text") == "abcd"
    assert field(response, "model_call_error") is None

    calls = recorded_calls(log_path)
    assert len(calls) == 1
    args = calls[0]
    assert "--output-format" in args
    idx = args.index("--output-format")
    assert idx + 1 < len(args) and args[idx + 1] == "stream-json"
    assert "--verbose" in args


def test_stream_json_result_error_is_failure(tmp_path, monkeypatch):
    log_path = install_recorder(tmp_path, monkeypatch, stream_stdout(True), 0)

    response = llm_endpoint.complete("hi", "claude-sonnet-5")

    assert field(response, "text") is None
    assert field(response, "model_call_error") is not None
    assert len(recorded_calls(log_path)) == 1


def test_plain_stdout_is_whole_reply(tmp_path, monkeypatch):
    log_path = install_recorder(tmp_path, monkeypatch, "hello\n", 0)

    response = llm_endpoint.complete("hi", "claude-sonnet-5")

    assert field(response, "text") == "hello\n"
    assert field(response, "model_call_error") is None
    assert len(recorded_calls(log_path)) == 1