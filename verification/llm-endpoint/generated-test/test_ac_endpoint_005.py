# hotdocs-criterion: sha256:c1ea70745650b71b33c26efe4b57e99450d678d040dde04386f09ba1f8ac71cf
"""AC-ENDPOINT-005: each provider dispatches through its own adapter.

Covers R-ENDPOINT-003.
"""

import ast
import json
import os
import stat
import sys
import urllib.request
from pathlib import Path

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _write_fake_claude(bin_dir, log_path):
    bin_dir.mkdir(parents=True, exist_ok=True)
    assistant_event = json.dumps(
        {
            "type": "assistant",
            "message": {"content": [{"type": "text", "text": "hello"}]},
        }
    )
    result_event = json.dumps(
        {"type": "result", "is_error": False, "result": "hello"}
    )
    source = (
        "#!" + sys.executable + "\n"
        "import json\n"
        "import os\n"
        "import sys\n"
        "try:\n"
        "    sys.stdin.read()\n"
        "except Exception:\n"
        "    pass\n"
        "with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "    f.write(json.dumps({'argv': sys.argv[1:], "
        "'key': os.environ.get('ANTHROPIC_API_KEY')}) + '\\n')\n"
        "print(" + repr(assistant_event) + ")\n"
        "print(" + repr(result_event) + ")\n"
    )
    script = bin_dir / "claude"
    script.write_text(source)
    script.chmod(
        script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
    )
    return script


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text().splitlines()
        if line.strip()
    ]


class _FakeResponse:
    status = 200

    def __init__(self, body):
        self._body = body
        self.headers = {}

    def read(self, *args, **kwargs):
        return self._body

    def getcode(self):
        return 200

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


# One reply body that carries every provider's success shape at once.
_REPLY_BODY = json.dumps(
    {
        # anthropic Messages API
        "content": [{"type": "text", "text": "ok"}],
        "stop_reason": "end_turn",
        # openai / openai-compatible Chat Completions
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "ok"},
                "finish_reason": "stop",
            }
        ],
        # gemini generateContent
        "candidates": [
            {"content": {"role": "model", "parts": [{"text": "ok"}]}}
        ],
        # ollama (generate and chat)
        "response": "ok",
        "message": {"role": "assistant", "content": "ok"},
        "done": True,
    }
).encode("utf-8")


def _request_url(request):
    if isinstance(request, urllib.request.Request):
        return request.full_url
    return str(request)


def _install_urlopen_recorder(monkeypatch):
    calls = []

    def fake_urlopen(request, *args, **kwargs):
        calls.append(_request_url(request))
        return _FakeResponse(_REPLY_BODY)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return calls


# ---------------------------------------------------------------------------
# Scenario 1: bare claude name, no hotdocs.toml -> claude-cli
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("key_set", [True, False])
def test_bare_claude_name_without_config_dispatches_through_claude_cli(
    tmp_path, monkeypatch, key_set
):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)

    log_path = tmp_path / "claude_calls.log"
    bin_dir = tmp_path / "bin"
    _write_fake_claude(bin_dir, log_path)
    monkeypatch.setenv(
        "PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
    )

    if key_set:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-dummy-key")
    else:
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    http_calls = _install_urlopen_recorder(monkeypatch)

    response = llm_endpoint.complete("Say hello.", "claude-sonnet-5")

    assert field(response, "backend") == "claude-cli"
    assert field(response, "model") == "claude-sonnet-5"
    assert field(response, "model_call_error") is None
    assert field(response, "text") == "hello"

    records = _read_log(log_path)
    assert len(records) == 1, records
    argv = records[0]["argv"]

    assert "--tools" in argv
    tools_index = argv.index("--tools")
    assert tools_index + 1 < len(argv)
    assert argv[tools_index + 1] == ""

    if key_set:
        assert "--bare" in argv
        assert "--safe-mode" not in argv
    else:
        assert "--safe-mode" in argv
        assert "--bare" not in argv

    assert http_calls == []


# ---------------------------------------------------------------------------
# Scenario 2: each HTTP provider through its own adapter
# ---------------------------------------------------------------------------


_HTTP_CASES = [
    ("anthropic:m", "anthropic", "https://api.anthropic.com"),
    ("openai:m", "openai", "https://api.openai.com/v1"),
    ("gemini:m", "gemini", "https://generativelanguage.googleapis.com"),
    ("ollama:m", "ollama", "http://localhost:11434"),
    ("openai-compatible:m", "openai-compatible", "http://h:8000/v1"),
]


@pytest.mark.parametrize("model, provider, url_prefix", _HTTP_CASES)
def test_prefixed_model_dispatches_over_http_through_its_own_adapter(
    tmp_path, monkeypatch, model, provider, url_prefix
):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    (work / "hotdocs.toml").write_text(
        "[llm]\n"
        'provider = "openai-compatible"\n'
        'model = "m"\n'
        'base_url = "http://h:8000/v1"\n'
    )

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-dummy")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-test-dummy")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-dummy")

    # A claude command that would record if it were ever run.
    claude_log = tmp_path / "claude_calls.log"
    bin_dir = tmp_path / "bin"
    _write_fake_claude(bin_dir, claude_log)
    monkeypatch.setenv(
        "PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
    )

    http_calls = _install_urlopen_recorder(monkeypatch)

    response = llm_endpoint.complete("Say ok.", model)

    assert field(response, "backend") == provider
    assert field(response, "model") == model
    assert field(response, "model_call_error") is None
    assert field(response, "text") is not None

    assert len(http_calls) >= 1, http_calls
    assert any(url.startswith(url_prefix) for url in http_calls), http_calls

    assert _read_log(claude_log) == []


# ---------------------------------------------------------------------------
# No dependency beyond the standard library
# ---------------------------------------------------------------------------


def _module_source_files():
    module_file = Path(llm_endpoint.__file__).resolve()
    if module_file.name == "__init__.py":
        return sorted(module_file.parent.rglob("*.py"))
    return [module_file]


def test_llm_endpoint_imports_only_the_standard_library():
    stdlib = set(getattr(sys, "stdlib_module_names", ()))
    if not stdlib:
        pytest.skip("sys.stdlib_module_names needs Python 3.10+")
    stdlib.add("__future__")

    own_names = {"llm_endpoint"}
    foreign = []
    for path in _module_source_files():
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level and node.level > 0:
                    continue
                names = [node.module or ""]
            else:
                continue
            for name in names:
                top = name.split(".")[0]
                if top and top not in stdlib and top not in own_names:
                    foreign.append((str(path), name))

    assert foreign == [], foreign