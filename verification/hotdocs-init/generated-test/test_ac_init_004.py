# hotdocs-criterion: sha256:bd3950247278831be80dd857e485487cdb0ce00c818fabef736e8f39b79ed13e
import importlib.metadata
import json
import os
import stat
from pathlib import Path

import hotdocs_init


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PROVIDERS = {
    "claude-cli": {
        "default_base_url": None,
        "default_api_key_env": None,
        "needs_base_url": False,
        "suggested_model": "claude-sonnet-5",
    },
    "anthropic": {
        "default_base_url": "https://api.anthropic.com",
        "default_api_key_env": "ANTHROPIC_API_KEY",
        "needs_base_url": False,
        "suggested_model": "claude-sonnet-5",
    },
    "openai": {
        "default_base_url": "https://api.openai.com/v1",
        "default_api_key_env": "OPENAI_API_KEY",
        "needs_base_url": False,
        "suggested_model": "gpt-x",
    },
    "openai-compatible": {
        "default_base_url": None,
        "default_api_key_env": None,
        "needs_base_url": True,
        "suggested_model": "",
    },
    "gemini": {
        "default_base_url": "https://generativelanguage.googleapis.com",
        "default_api_key_env": "GEMINI_API_KEY",
        "needs_base_url": False,
        "suggested_model": "gemini-4-argon",
    },
    "ollama": {
        "default_base_url": "http://localhost:11434",
        "default_api_key_env": None,
        "needs_base_url": False,
        "suggested_model": "llama3.2",
    },
}

OLLAMA_OPENAI = [
    {
        "provider": "ollama",
        "available": False,
        "reason": "not running",
        "suggested_model": "llama3.2",
        "api_key_env": None,
    },
    {
        "provider": "openai",
        "available": True,
        "reason": "key set",
        "suggested_model": "gpt-x",
        "api_key_env": "OPENAI_API_KEY",
    },
]


def fake_endpoint_source(log_path, detected):
    return (
        "import json\n"
        "import tomllib\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "_DETECTED = " + repr(detected) + "\n"
        "PROVIDERS = " + repr(PROVIDERS) + "\n"
        "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "\n"
        "def detect_providers(env=None, probe_ollama=True):\n"
        "    _log({'call': 'detect_providers'})\n"
        "    return [dict(e) for e in _DETECTED]\n"
        "\n"
        "\n"
        "def check_connection(provider, model, base_url=None, api_key_env=None,\n"
        "                     timeout_seconds=30, auth=None):\n"
        "    _log({'call': 'check_connection', 'provider': provider, 'model': model})\n"
        "    return {'ok': True, 'error': None}\n"
        "\n"
        "\n"
        "def save_config(config_path, provider, model, base_url=None,\n"
        "                api_key_env=None, timeout_seconds=None, auth=None):\n"
        "    _log({'call': 'save_config', 'provider': provider, 'model': model,\n"
        "          'base_url': base_url, 'api_key_env': api_key_env,\n"
        "          'timeout_seconds': timeout_seconds, 'auth': auth})\n"
        "    path = Path(config_path)\n"
        "    path.parent.mkdir(parents=True, exist_ok=True)\n"
        "    lines = ['[llm]', 'provider = ' + json.dumps(provider),\n"
        "             'model = ' + json.dumps(model)]\n"
        "    for name, value in (('base_url', base_url), ('api_key_env', api_key_env),\n"
        "                        ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
        "        if value is not None:\n"
        "            lines.append(name + ' = ' + json.dumps(value))\n"
        "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
        "\n"
        "\n"
        "def load_config(config_path=None):\n"
        "    _log({'call': 'load_config'})\n"
        "    path = Path(config_path) if config_path is not None else Path('hotdocs.toml')\n"
        "    if not path.is_file():\n"
        "        return None\n"
        "    data = tomllib.loads(path.read_bytes().decode('utf-8'))\n"
        "    llm = data.get('llm')\n"
        "    if llm is None:\n"
        "        return None\n"
        "    return {k: llm.get(k) for k in ('provider', 'model', 'base_url',\n"
        "                                    'api_key_env', 'timeout_seconds', 'auth')}\n"
    )


def make_tool_root(tmp_path, detected, with_endpoint=True):
    tool = tmp_path / "tool"
    slugs = tool / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n", encoding="utf-8")
    (tool / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    log = tmp_path / "logs" / "calls.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    if with_endpoint:
        ep = tool / "gen" / "llm-endpoint"
        ep.mkdir(parents=True)
        (ep / "llm_endpoint.py").write_text(
            fake_endpoint_source(log, detected), encoding="utf-8"
        )
    return tool, log


def make_project(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    return proj


def read_log(log):
    if not log.is_file():
        return []
    return [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]


def save_calls(log):
    return [e for e in read_log(log) if e.get("call") == "save_config"]


class Asker:
    def __init__(self, answers, pad_empty=True):
        self.answers = list(answers)
        self.questions = []
        self.pad_empty = pad_empty

    def __call__(self, prompt=""):
        self.questions.append(prompt)
        if len(self.questions) > 30:
            raise EOFError("too many questions")
        if self.answers:
            return self.answers.pop(0)
        if self.pad_empty:
            return ""
        raise EOFError("no more answers")


class Out:
    def __init__(self):
        self.lines = []

    def __call__(self, *args, **kwargs):
        self.lines.append(" ".join(str(a) for a in args))

    def text(self):
        return "\n".join(self.lines)


def run_init(argv, tool, proj, asker, out, env=None):
    return hotdocs_init.run(
        argv,
        tool_root=tool,
        input_fn=asker,
        output_fn=out,
        env=env if env is not None else dict(os.environ),
        cwd=proj,
    )


def test_interactive_all_empty_answers_take_defaults(tmp_path):
    tool, log = make_tool_root(tmp_path, OLLAMA_OPENAI)
    proj = make_project(tmp_path)
    asker = Asker([])
    out = Out()
    run_init([str(proj), "--no-test"], tool, proj, asker, out)

    q = asker.questions
    assert len(q) == 3, q
    assert all(x.endswith(" ") for x in q), q
    assert "provider" in q[0].lower(), q
    assert "model" in q[1].lower(), q
    assert "key" in q[2].lower() or "env" in q[2].lower(), q
    assert not any("url" in x.lower() for x in q), q

    text = out.text()
    assert "ollama" in text
    assert "openai" in text

    calls = save_calls(log)
    assert len(calls) == 1, calls
    call = calls[0]
    assert call["provider"] == "openai"
    assert call["model"] == "gpt-x"
    assert call["api_key_env"] == "OPENAI_API_KEY"
    assert call["timeout_seconds"] is None


def test_unrecognised_provider_answer_is_asked_again(tmp_path):
    tool, log = make_tool_root(tmp_path, OLLAMA_OPENAI)
    proj = make_project(tmp_path)
    asker = Asker(["bogus", "2"])
    out = Out()
    run_init([str(proj), "--no-test"], tool, proj, asker, out)

    q = asker.questions
    assert len(q) >= 2, q
    assert q[1] == q[0], q
    assert "provider" in q[0].lower(), q

    calls = save_calls(log)
    assert len(calls) == 1, calls
    assert calls[0]["provider"] == "openai"


def test_needs_base_url_model_and_url_reasked_when_empty(tmp_path):
    detected = [
        {
            "provider": "openai-compatible",
            "available": True,
            "reason": "configurable",
            "suggested_model": "",
            "api_key_env": None,
        }
    ]
    tool, log = make_tool_root(tmp_path, detected)
    proj = make_project(tmp_path)
    asker = Asker(["openai-compatible", "", "m", "", "http://h/v1", ""], pad_empty=False)
    out = Out()
    run_init([str(proj), "--no-test"], tool, proj, asker, out)

    q = asker.questions
    assert len(q) == 6, q
    assert "model" in q[1].lower(), q
    assert q[2] == q[1], q
    assert "url" in q[3].lower(), q
    assert q[4] == q[3], q
    assert "key" in q[5].lower() or "env" in q[5].lower(), q

    calls = save_calls(log)
    assert len(calls) == 1, calls
    call = calls[0]
    assert call["provider"] == "openai-compatible"
    assert call["model"] == "m"
    assert call["base_url"] == "http://h/v1"
    assert call["api_key_env"] is None
    assert call["timeout_seconds"] is None


def test_claude_cli_asks_no_base_url_or_api_key(tmp_path):
    detected = [
        {
            "provider": "claude-cli",
            "available": True,
            "reason": "claude on PATH",
            "suggested_model": "claude-sonnet-5",
            "api_key_env": None,
        }
    ]
    tool, log = make_tool_root(tmp_path, detected)
    proj = make_project(tmp_path)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    claude = bindir / "claude"
    claude.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    env = dict(os.environ)
    env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")

    asker = Asker([])
    out = Out()
    rc = run_init([str(proj), "--no-test"], tool, proj, asker, out, env=env)

    q = asker.questions
    assert len(q) == 2, q
    assert "provider" in q[0].lower(), q
    assert "model" in q[1].lower(), q
    assert not any("url" in x.lower() for x in q), q
    assert rc == 0

    calls = save_calls(log)
    assert len(calls) == 1, calls
    assert calls[0]["provider"] == "claude-cli"
    assert calls[0]["base_url"] is None
    assert calls[0]["api_key_env"] is None


def test_missing_llm_endpoint_reports_and_carries_on(tmp_path):
    tool, log = make_tool_root(tmp_path, OLLAMA_OPENAI, with_endpoint=False)
    proj = make_project(tmp_path)
    asker = Asker([])
    out = Out()
    rc = run_init([str(proj), "--yes"], tool, proj, asker, out)

    assert "provider not configured: gen/llm-endpoint is missing" in out.lines, out.lines
    assert rc == 0
    assert not (proj / "hotdocs.toml").exists()


def test_existing_hotdocs_toml_is_kept(tmp_path):
    tool, log = make_tool_root(tmp_path, OLLAMA_OPENAI)
    proj = make_project(tmp_path)
    toml = proj / "hotdocs.toml"
    original = b'[llm]\nprovider = "openai"\nmodel = "gpt-x"\n'
    toml.write_bytes(original)

    asker = Asker([])
    out = Out()
    run_init([str(proj), "--no-test"], tool, proj, asker, out)

    assert save_calls(log) == []
    assert toml.read_bytes() == original
    assert not any("provider" in x.lower() for x in asker.questions), asker.questions
    assert "hotdocs.toml" in out.text(), out.lines