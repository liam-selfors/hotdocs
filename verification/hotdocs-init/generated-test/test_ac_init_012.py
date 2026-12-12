# hotdocs-criterion: sha256:a5325263fe4076a60a1032858cbb764e3ab884174c9489797195606e4d4d4b64
import importlib.metadata
import json
import os
import stat
from pathlib import Path

import hotdocs_init


PROVIDER_NAMES = ["claude-cli", "anthropic", "openai", "openai-compatible", "gemini", "ollama"]

OK_RESULT = {"ok": True, "error": None}
AUTH_FAIL_RESULT = {
    "ok": False,
    "error": {"category": "auth", "message": "claude command failed (auth)"},
}
CONFIG = {
    "provider": "claude-cli",
    "model": "m",
    "base_url": None,
    "api_key_env": None,
    "timeout_seconds": None,
    "auth": "login",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def fake_llm_endpoint_source(log_path, config, conn_result):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "CONFIG = " + repr(config) + "\n"
        "RESULT = " + repr(conn_result) + "\n"
        "\n"
        "PROVIDERS = {\n"
        "    'claude-cli': {'default_base_url': None, 'default_api_key_env': None,\n"
        "                   'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},\n"
        "    'anthropic': {'default_base_url': 'https://api.anthropic.com',\n"
        "                  'default_api_key_env': 'ANTHROPIC_API_KEY',\n"
        "                  'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},\n"
        "    'openai': {'default_base_url': 'https://api.openai.com/v1',\n"
        "               'default_api_key_env': 'OPENAI_API_KEY',\n"
        "               'needs_base_url': False, 'suggested_model': 'gpt-6-astra'},\n"
        "    'openai-compatible': {'default_base_url': None, 'default_api_key_env': None,\n"
        "                          'needs_base_url': True, 'suggested_model': ''},\n"
        "    'gemini': {'default_base_url': 'https://generativelanguage.googleapis.com',\n"
        "               'default_api_key_env': 'GEMINI_API_KEY',\n"
        "               'needs_base_url': False, 'suggested_model': 'gemini-4-argon'},\n"
        "    'ollama': {'default_base_url': 'http://localhost:11434', 'default_api_key_env': None,\n"
        "               'needs_base_url': False, 'suggested_model': 'llama3.2'},\n"
        "}\n"
        "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "\n"
        "def detect_providers(env=None, probe_ollama=True):\n"
        "    _log({'call': 'detect_providers', 'probe_ollama': probe_ollama})\n"
        "    out = []\n"
        "    for name, info in PROVIDERS.items():\n"
        "        out.append({\n"
        "            'provider': name,\n"
        "            'available': name == 'claude-cli',\n"
        "            'reason': 'claude on PATH' if name == 'claude-cli' else 'not configured',\n"
        "            'suggested_model': info['suggested_model'],\n"
        "            'api_key_env': info['default_api_key_env'],\n"
        "        })\n"
        "    return out\n"
        "\n"
        "\n"
        "def check_connection(provider, model, base_url=None, api_key_env=None,\n"
        "                     timeout_seconds=30, auth=None):\n"
        "    _log({'call': 'check_connection', 'provider': provider, 'model': model,\n"
        "          'base_url': base_url, 'api_key_env': api_key_env,\n"
        "          'timeout_seconds': timeout_seconds, 'auth': auth})\n"
        "    return json.loads(json.dumps(RESULT))\n"
        "\n"
        "\n"
        "def save_config(config_path, provider, model, base_url=None, api_key_env=None,\n"
        "                timeout_seconds=None, auth=None):\n"
        "    _log({'call': 'save_config', 'config_path': str(config_path)})\n"
        "    path = Path(config_path)\n"
        "    path.parent.mkdir(parents=True, exist_ok=True)\n"
        "    lines = ['[llm]', 'provider = ' + json.dumps(provider), 'model = ' + json.dumps(model)]\n"
        "    for name, value in (('base_url', base_url), ('api_key_env', api_key_env),\n"
        "                        ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
        "        if value is not None:\n"
        "            lines.append(name + ' = ' + json.dumps(value))\n"
        "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
        "\n"
        "\n"
        "def load_config(config_path=None):\n"
        "    _log({'call': 'load_config', 'config_path': None if config_path is None else str(config_path)})\n"
        "    if CONFIG is None:\n"
        "        return None\n"
        "    return dict(CONFIG)\n"
    )


def build_tool_root(tmp_path, log_path, config, conn_result):
    tool_root = tmp_path / "tool"
    ep = tool_root / "gen" / "llm-endpoint"
    ep.mkdir(parents=True)
    (ep / "llm_endpoint.py").write_text(
        fake_llm_endpoint_source(log_path, config, conn_result), encoding="utf-8"
    )
    slugs = tool_root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nA small example product.\n", encoding="utf-8")
    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool_root


def build_env(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    claude = bindir / "claude"
    claude.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    env = dict(os.environ)
    env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
    return env


def build_initialised_project(tmp_path):
    project = tmp_path / "proj"
    project.mkdir()
    (project / ".hotdocs-tool.json").write_text(
        json.dumps({"tool_version": "9.8.7a1"}) + "\n", encoding="utf-8"
    )
    (project / "hotdocs.toml").write_text(
        "[llm]\n"
        "provider = " + json.dumps("claude-cli") + "\n"
        "model = " + json.dumps("m") + "\n"
        "auth = " + json.dumps("login") + "\n",
        encoding="utf-8",
    )
    return project


def snapshot(root):
    snap = {}
    for p in sorted(Path(root).rglob("*")):
        rel = str(p.relative_to(root))
        if p.is_file():
            snap[rel] = ("file", p.read_bytes(), p.stat().st_mtime_ns)
        else:
            snap[rel] = ("dir",)
    return snap


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def calls_named(log_path, name):
    return [e for e in read_log(log_path) if e.get("call") == name]


class Harness:
    def __init__(self):
        self.out_chunks = []
        self.questions = []

    def output_fn(self, *args, **kwargs):
        sep = kwargs.get("sep", " ")
        self.out_chunks.append(sep.join(str(a) for a in args))

    def input_fn(self, prompt=""):
        self.questions.append(prompt)
        return ""

    def lines(self):
        result = []
        for chunk in self.out_chunks:
            result.extend(chunk.split("\n"))
        return result


def run_check(tmp_path, config, conn_result, argv_extra=None, initialised=True):
    log_path = tmp_path / "calls.log"
    tool_root = build_tool_root(tmp_path, log_path, config, conn_result)
    env = build_env(tmp_path)
    if initialised:
        project = build_initialised_project(tmp_path)
    else:
        project = tmp_path / "proj"
        project.mkdir()
    before = snapshot(project)
    h = Harness()
    argv = [str(project), "--check"] + list(argv_extra or [])
    code = hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=h.input_fn,
        output_fn=h.output_fn,
        env=env,
    )
    after = snapshot(project)
    return code, h, project, before, after, log_path


def test_check_connection_ok(tmp_path, capsys):
    code, h, project, before, after, log_path = run_check(tmp_path, CONFIG, OK_RESULT)
    captured = capsys.readouterr()
    lines = h.lines()

    assert "connection ok" in lines, lines

    cc = calls_named(log_path, "check_connection")
    assert len(cc) == 1, read_log(log_path)
    assert cc[0]["provider"] == "claude-cli"
    assert cc[0]["model"] == "m"
    assert cc[0]["auth"] == "login"

    assert h.questions == []
    assert calls_named(log_path, "save_config") == []
    assert after == before

    for line in lines + captured.out.split("\n"):
        assert not line.startswith("hotdocs lint"), line

    assert code == 0


def test_check_connection_failed(tmp_path, capsys):
    code, h, project, before, after, log_path = run_check(tmp_path, CONFIG, AUTH_FAIL_RESULT)
    capsys.readouterr()
    lines = h.lines()

    assert "connection failed: auth: claude command failed (auth)" in lines, lines
    assert h.questions == []
    assert calls_named(log_path, "save_config") == []
    assert after == before
    assert code == 3


def test_check_no_llm_table(tmp_path, capsys):
    code, h, project, before, after, log_path = run_check(tmp_path, None, OK_RESULT)
    capsys.readouterr()
    lines = h.lines()

    assert "missing: a model provider" in lines, lines
    assert "  fix: hotdocs init --reconfigure" in lines, lines
    assert calls_named(log_path, "check_connection") == []
    assert h.questions == []
    assert calls_named(log_path, "save_config") == []
    assert after == before
    assert code == 3


def test_check_not_initialised(tmp_path, capsys):
    code, h, project, before, after, log_path = run_check(
        tmp_path, CONFIG, OK_RESULT, initialised=False
    )
    captured = capsys.readouterr()

    assert "not an initialised project: " + str(project) in captured.err, captured.err
    assert before == {}
    assert after == {}
    assert sorted(p.name for p in project.iterdir()) == []
    assert code == 1


def test_check_with_example_is_usage_error(tmp_path, capsys):
    code, h, project, before, after, log_path = run_check(
        tmp_path, CONFIG, OK_RESULT, argv_extra=["--example"]
    )
    capsys.readouterr()
    assert code == 2