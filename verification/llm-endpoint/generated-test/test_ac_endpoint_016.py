# hotdocs-criterion: sha256:b7991d5756dece252b2d0107239cb59d8681db592158b0a15067040e90899420
import json
import os
import stat
import sys

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _setup(tmp_path, monkeypatch, body_lines):
    work = tmp_path / "work"
    work.mkdir()
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log_path = tmp_path / "recorder.log"

    (work / "hotdocs.toml").write_text(
        "[llm]\n"
        + "provider = " + json.dumps("claude-cli") + "\n"
        + "model = " + json.dumps("m") + "\n"
        + "auth = " + json.dumps("key") + "\n",
        encoding="utf-8",
    )

    source = (
        "#!" + sys.executable + "\n"
        + "import os\n"
        + "import sys\n"
        + "try:\n"
        + "    sys.stdin.read()\n"
        + "except Exception:\n"
        + "    pass\n"
        + "with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        + "    f.write(repr([sys.argv[1:], os.environ.get('ANTHROPIC_API_KEY')]) + '\\n')\n"
        + "".join(line + "\n" for line in body_lines)
        + "sys.stdout.flush()\n"
        + "sys.stderr.flush()\n"
        + "sys.exit(1)\n"
    )
    script = bindir / "claude"
    script.write_text(source, encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    monkeypatch.setenv("PATH", str(bindir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-77")
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.chdir(work)
    return log_path


def _error(response):
    err = field(response, "model_call_error")
    assert err is not None
    return field(err, "category"), field(err, "message")


def test_auth_failure_detail_is_first_nonblank_stderr_line_redacted(tmp_path, monkeypatch):
    log_path = _setup(
        tmp_path,
        monkeypatch,
        ["sys.stderr.write(" + repr("\ninvalid api key sk-test-77 rejected\n") + ")"],
    )
    response = llm_endpoint.complete("hi", "m")
    assert log_path.is_file() and log_path.read_text().strip()
    category, message = _error(response)
    assert {"category": category, "message": message} == {
        "category": "auth",
        "message": "claude command failed (auth): claude said: invalid api key [redacted] rejected",
    }
    assert "sk-test-77" not in message


def test_network_failure_detail_is_cut_to_200_characters(tmp_path, monkeypatch):
    line = "network down" + "x" * 300
    log_path = _setup(
        tmp_path,
        monkeypatch,
        ["sys.stderr.write(" + repr(line + "\n") + ")"],
    )
    response = llm_endpoint.complete("hi", "m")
    assert log_path.is_file() and log_path.read_text().strip()
    category, message = _error(response)
    assert category == "network"
    assert message == "claude command failed (network): claude said: network down" + "x" * 188


def test_result_event_error_text_is_quoted(tmp_path, monkeypatch):
    event = json.dumps(
        {"type": "result", "subtype": "error", "is_error": True, "result": "Overloaded, retry later"}
    )
    log_path = _setup(
        tmp_path,
        monkeypatch,
        ["sys.stdout.write(" + repr(event + "\n") + ")"],
    )
    response = llm_endpoint.complete("hi", "m")
    assert log_path.is_file() and log_path.read_text().strip()
    category, message = _error(response)
    assert {"category": category, "message": message} == {
        "category": "network",
        "message": "claude command failed (network): claude said: Overloaded, retry later",
    }