# hotdocs-criterion: sha256:c1365455ff377f6694d84dc727be7a0ce0236db1025187497d4270ce88706926
"""AC-INIT-004: init configures the provider (R-INIT-004)."""

import importlib.metadata
import json
import os
import stat
from pathlib import Path

import hotdocs_init


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


STANDARD_PROVIDERS = {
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

FAKE_BODY = (
    "\n"
    "def _log(name, **data):\n"
    "    entry = {'fn': name}\n"
    "    entry.update(data)\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry, default=str) + '\\n')\n"
    "\n"
    "def detect_providers(env=None, probe_ollama=True):\n"
    "    _log('detect_providers', has_env=env is not None, probe_ollama=probe_ollama)\n"
    "    return [dict(e) for e in LISTING]\n"
    "\n"
    "def check_connection(provider, model, base_url=None, api_key_env=None,\n"
    "                     timeout_seconds=30, auth=None):\n"
    "    _log('check_connection', provider=provider, model=model, base_url=base_url,\n"
    "         api_key_env=api_key_env, timeout_seconds=timeout_seconds, auth=auth)\n"
    "    if provider not in PROVIDERS:\n"
    "        raise ValueError('unknown provider: ' + str(provider))\n"
    "    if PROVIDERS[provider]['needs_base_url'] and not base_url:\n"
    "        raise ValueError('base_url is required for ' + str(provider))\n"
    "    return {'ok': True, 'error': None}\n"
    "\n"
    "def save_config(config_path, provider, model, base_url=None,\n"
    "                api_key_env=None, timeout_seconds=None, auth=None):\n"
    "    _log('save_config', config_path=str(config_path), provider=provider,\n"
    "         model=model, base_url=base_url, api_key_env=api_key_env,\n"
    "         timeout_seconds=timeout_seconds, auth=auth)\n"
    "    p = Path(config_path)\n"
    "    p.parent.mkdir(parents=True, exist_ok=True)\n"
    "    lines = ['[llm]', 'provider = ' + json.dumps(provider),\n"
    "             'model = ' + json.dumps(model)]\n"
    "    for name, value in (('base_url', base_url), ('api_key_env', api_key_env),\n"
    "                        ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
    "        if value is not None:\n"
    "            lines.append(name + ' = ' + json.dumps(value))\n"
    "    p.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
    "\n"
    "def load_config(config_path=None):\n"
    "    _log('load_config', config_path=str(config_path))\n"
    "    if config_path is None:\n"
    "        config_path = 'hotdocs.toml'\n"
    "    p = Path(config_path)\n"
    "    if not p.is_file():\n"
    "        return None\n"
    "    import tomllib\n"
    "    data = tomllib.loads(p.read_bytes().decode('utf-8'))\n"
    "    llm = data.get('llm')\n"
    "    if llm is None:\n"
    "        return None\n"
    "    return {k: llm.get(k) for k in ('provider', 'model', 'base_url',\n"
    "                                    'api_key_env', 'timeout_seconds', 'auth')}\n"
)


def make_tool_root(tmp_path, listing, with_endpoint=True):
    tool = tmp_path / "tool"
    tool.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")
    (tool / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    (tool / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    slugs = tool / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nExample product spec.\n", encoding="utf-8")
    (tool / "gen").mkdir()
    if with_endpoint:
        endpoint = tool / "gen" / "llm-endpoint"
        endpoint.mkdir()
        source = (
            "import json\n"
            "from pathlib import Path\n"
            "\n"
            "LOG = " + repr(str(log)) + "\n"
            "LISTING = " + repr(listing) + "\n"
            "PROVIDERS = " + repr(STANDARD_PROVIDERS) + "\n"
            + FAKE_BODY
        )
        (endpoint / "llm_endpoint.py").write_text(source, encoding="utf-8")
    return tool, log


def make_env(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    claude = bindir / "claude"
    claude.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return {"PATH": str(bindir)}


def make_project(tmp_path):
    project = tmp_path / "proj"
    project.mkdir()
    return project


def classify(prompt):
    text = prompt.lower()
    if "url" in text:
        return "base_url"
    if "api" in text or "key" in text or "variable" in text:
        return "api_key"
    if "model" in text:
        return "model"
    if "provider" in text:
        return "provider"
    return "other"


class Script:
    def __init__(self, answers=None):
        self.answers = {k: list(v) for k, v in (answers or {}).items()}
        self.asked = []

    def __call__(self, prompt=""):
        prompt = str(prompt)
        self.asked.append((classify(prompt), prompt))
        if len(self.asked) > 60:
            raise EOFError("too many questions")
        queue = self.answers.get(classify(prompt))
        if queue:
            return queue.pop(0)
        return ""

    def kinds(self):
        return [k for k, _ in self.asked if k != "other"]


class Output:
    def __init__(self):
        self.lines = []

    def __call__(self, *args, **kwargs):
        self.lines.append(" ".join(str(a) for a in args))

    def text(self):
        return "\n".join(self.lines)

    def stripped_lines(self):
        return [line.strip() for o in self.lines for line in o.splitlines()]


def read_log(log):
    entries = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entries.append(json.loads(line))
    return entries


def save_calls(log):
    return [e for e in read_log(log) if e["fn"] == "save_config"]


def run_init(argv, tool, project, script, output, env):
    return hotdocs_init.run(
        argv,
        tool_root=tool,
        input_fn=script,
        output_fn=output,
        env=env,
        cwd=str(project),
    )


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
        "reason": "OPENAI_API_KEY is set",
        "suggested_model": "gpt-x",
        "api_key_env": "OPENAI_API_KEY",
    },
]


def test_empty_answers_take_first_available_defaults(tmp_path):
    tool, log = make_tool_root(tmp_path, OLLAMA_OPENAI)
    project = make_project(tmp_path)
    env = make_env(tmp_path)
    script = Script()
    output = Output()

    run_init([str(project)], tool, project, script, output, env)

    for _, prompt in script.asked:
        assert prompt.endswith(" "), prompt
    assert script.kinds() == ["provider", "model", "api_key"], script.asked
    text = output.text()
    assert "ollama" in text
    assert "openai" in text

    calls = save_calls(log)
    assert len(calls) == 1, calls
    call = calls[0]
    assert call["provider"] == "openai"
    assert call["model"] == "gpt-x"
    assert call["api_key_env"] == "OPENAI_API_KEY"
    assert call["base_url"] is None
    assert call["timeout_seconds"] is None
    assert Path(call["config_path"]).name == "hotdocs.toml"


def test_unrecognised_provider_is_asked_again_and_number_selects(tmp_path):
    tool, log = make_tool_root(tmp_path, OLLAMA_OPENAI)
    project = make_project(tmp_path)
    env = make_env(tmp_path)
    script = Script({"provider": ["bogus", "2"]})
    output = Output()

    run_init([str(project)], tool, project, script, output, env)

    kinds = script.kinds()
    assert kinds.count("provider") == 2, script.asked
    assert kinds[:2] == ["provider", "provider"], script.asked
    assert "base_url" not in kinds

    calls = save_calls(log)
    assert len(calls) == 1, calls
    assert calls[0]["provider"] == "openai"
    assert calls[0]["model"] == "gpt-x"


def test_openai_compatible_asks_model_and_base_url_again_when_empty(tmp_path):
    listing = [
        {
            "provider": "openai-compatible",
            "available": True,
            "reason": "",
            "suggested_model": "",
            "api_key_env": None,
        },
    ]
    tool, log = make_tool_root(tmp_path, listing)
    project = make_project(tmp_path)
    env = make_env(tmp_path)
    script = Script(
        {
            "provider": ["openai-compatible"],
            "model": ["", "m"],
            "base_url": ["", "http://h/v1"],
            "api_key": [""],
        }
    )
    output = Output()

    run_init([str(project)], tool, project, script, output, env)

    for _, prompt in script.asked:
        assert prompt.endswith(" "), prompt
    assert script.kinds() == [
        "provider",
        "model",
        "model",
        "base_url",
        "base_url",
        "api_key",
    ], script.asked

    calls = save_calls(log)
    assert len(calls) == 1, calls
    call = calls[0]
    assert call["provider"] == "openai-compatible"
    assert call["model"] == "m"
    assert call["base_url"] == "http://h/v1"
    assert call["api_key_env"] is None
    assert call["timeout_seconds"] is None


def test_claude_cli_asks_no_base_url_or_api_key(tmp_path):
    listing = [
        {
            "provider": "claude-cli",
            "available": True,
            "reason": "claude found on PATH",
            "suggested_model": "claude-sonnet-5",
            "api_key_env": None,
        },
    ]
    tool, log = make_tool_root(tmp_path, listing)
    project = make_project(tmp_path)
    env = make_env(tmp_path)
    script = Script()
    output = Output()

    rc = run_init([str(project)], tool, project, script, output, env)

    kinds = script.kinds()
    assert "base_url" not in kinds, script.asked
    assert "api_key" not in kinds, script.asked
    assert rc == 0, output.text()

    calls = save_calls(log)
    assert len(calls) == 1, calls
    assert calls[0]["provider"] == "claude-cli"
    assert calls[0]["base_url"] is None
    assert calls[0]["api_key_env"] is None


def test_missing_llm_endpoint_reports_and_carries_on(tmp_path):
    tool, log = make_tool_root(tmp_path, OLLAMA_OPENAI, with_endpoint=False)
    project = make_project(tmp_path)
    env = make_env(tmp_path)
    script = Script()
    output = Output()

    rc = run_init([str(project), "--yes"], tool, project, script, output, env)

    assert (
        "provider not configured: gen/llm-endpoint is missing"
        in output.stripped_lines()
    ), output.lines
    assert rc == 0, output.text()
    assert not (project / "hotdocs.toml").exists()


def test_existing_hotdocs_toml_is_kept(tmp_path):
    tool, log = make_tool_root(tmp_path, OLLAMA_OPENAI)
    project = make_project(tmp_path)
    env = make_env(tmp_path)
    config = project / "hotdocs.toml"
    original = b'[llm]\nprovider = "openai"\nmodel = "gpt-x"\n'
    config.write_bytes(original)
    script = Script()
    output = Output()

    run_init([str(project)], tool, project, script, output, env)

    assert "provider" not in script.kinds(), script.asked
    assert save_calls(log) == []
    assert config.read_bytes() == original
    assert "hotdocs.toml" in output.text(), output.lines