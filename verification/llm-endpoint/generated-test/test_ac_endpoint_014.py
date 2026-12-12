# hotdocs-criterion: sha256:87f1eea2da95612c99081e1f0fde1336f7ae1d586b21af167b874432c2012ccf
import json
import os
import stat
import sys

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SUCCESS_BODY = (
    "events = [\n"
    "    {'type': 'system', 'subtype': 'init'},\n"
    "    {'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': 'hello'}]}},\n"
    "    {'type': 'result', 'is_error': False, 'result': 'hello'},\n"
    "]\n"
    "for event in events:\n"
    "    sys.stdout.write(json.dumps(event) + '\\n')\n"
    "sys.stdout.flush()\n"
    "sys.exit(0)\n"
)


def failure_body(stream_name, text):
    return (
        "data = " + repr(text) + ".encode('utf-8') + b'\\n'\n"
        "getattr(sys, " + repr(stream_name) + ").buffer.write(data)\n"
        "getattr(sys, " + repr(stream_name) + ").flush()\n"
        "sys.exit(1)\n"
    )


def install_recorder(tmp_path, monkeypatch, body):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_path = tmp_path / "recorder.log"
    source = (
        "#!" + sys.executable + "\n"
        "import json\n"
        "import os\n"
        "import sys\n"
        "try:\n"
        "    sys.stdin.read()\n"
        "except Exception:\n"
        "    pass\n"
        "with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as handle:\n"
        "    handle.write(json.dumps({'args': sys.argv[1:], "
        "'key': os.environ.get('ANTHROPIC_API_KEY')}) + '\\n')\n"
        + body
    )
    script = bin_dir / "claude"
    script.write_text(source, encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    return log_path


def write_config(tmp_path, monkeypatch, auth):
    work = tmp_path / "work"
    work.mkdir()
    text = '[llm]\nprovider = "claude-cli"\nmodel = "m"\n'
    if auth is not None:
        text = text + 'auth = "' + auth + '"\n'
    (work / "hotdocs.toml").write_text(text, encoding="utf-8")
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.chdir(work)


def read_records(log_path):
    lines = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [json.loads(line) for line in lines]


def test_login_auth_uses_safe_mode_and_strips_key(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k1")
    write_config(tmp_path, monkeypatch, "login")
    log_path = install_recorder(tmp_path, monkeypatch, SUCCESS_BODY)

    response = llm_endpoint.complete("hi", "m")

    assert field(response, "model_call_error") is None
    records = read_records(log_path)
    assert len(records) == 1
    args = records[0]["args"]
    assert "--safe-mode" in args
    assert "--bare" not in args
    assert records[0]["key"] is None


def test_key_auth_uses_bare_and_keeps_key(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k1")
    write_config(tmp_path, monkeypatch, "key")
    log_path = install_recorder(tmp_path, monkeypatch, SUCCESS_BODY)

    response = llm_endpoint.complete("hi", "m")

    assert field(response, "model_call_error") is None
    records = read_records(log_path)
    assert len(records) == 1
    assert "--bare" in records[0]["args"]
    assert records[0]["key"] == "k1"


def test_unset_auth_with_key_set_explains_key_override(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k1")
    write_config(tmp_path, monkeypatch, None)
    install_recorder(tmp_path, monkeypatch, failure_body("stderr", "Invalid API key"))

    response = llm_endpoint.complete("hi", "m")

    assert field(response, "text") is None
    assert field(response, "model_call_error") == {
        "category": "auth",
        "message": (
            "claude command failed (auth): ANTHROPIC_API_KEY is set, so claude used it "
            "instead of your claude.ai login; unset it, or set auth = \"login\" in "
            "hotdocs.toml's [llm] table"
        ),
    }


def test_unset_auth_without_key_gives_login_hint(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    write_config(tmp_path, monkeypatch, None)
    install_recorder(
        tmp_path, monkeypatch, failure_body("stdout", "Not logged in \u00b7 Please run /login")
    )

    response = llm_endpoint.complete("hi", "m")

    assert field(response, "text") is None
    assert field(response, "model_call_error") == {
        "category": "auth",
        "message": (
            "claude command failed (auth): claude said: Not logged in \u00b7 Please run /login; "
            "sign in by running claude once in a terminal (a sandbox can keep claude from "
            "reading its saved login), or use an API key with auth = \"key\""
        ),
    }


def test_key_auth_failure_quotes_claude(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k1")
    write_config(tmp_path, monkeypatch, "key")
    install_recorder(tmp_path, monkeypatch, failure_body("stderr", "Invalid API key"))

    response = llm_endpoint.complete("hi", "m")

    assert field(response, "text") is None
    assert field(response, "model_call_error") == {
        "category": "auth",
        "message": "claude command failed (auth): claude said: Invalid API key",
    }