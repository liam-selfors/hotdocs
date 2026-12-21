# hotdocs-criterion: sha256:7fb8ec6b9b400b8641d423b2e42de244a5d0aa476f72c78740dd5e05787c31ce
import json
import os
import stat
import sys
from pathlib import Path

import pytest

import hotdocs_init


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_ENDPOINT_BODY = (
    "import json\n"
    "\n"
    "PROVIDERS = {\n"
    "    'claude-cli': {'default_base_url': None, 'default_api_key_env': None, 'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},\n"
    "    'anthropic': {'default_base_url': 'https://api.anthropic.com', 'default_api_key_env': 'ANTHROPIC_API_KEY', 'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},\n"
    "    'openai': {'default_base_url': 'https://api.openai.com/v1', 'default_api_key_env': 'OPENAI_API_KEY', 'needs_base_url': False, 'suggested_model': 'gpt-6-astra'},\n"
    "    'openai-compatible': {'default_base_url': None, 'default_api_key_env': None, 'needs_base_url': True, 'suggested_model': ''},\n"
    "    'gemini': {'default_base_url': 'https://generativelanguage.googleapis.com', 'default_api_key_env': 'GEMINI_API_KEY', 'needs_base_url': False, 'suggested_model': 'gemini-4-argon'},\n"
    "    'ollama': {'default_base_url': 'http://localhost:11434', 'default_api_key_env': None, 'needs_base_url': False, 'suggested_model': 'llama3.2'},\n"
    "}\n"
    "\n"
    "\n"
    "def _log(name, args):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'call': name, 'args': args}) + '\\n')\n"
    "\n"
    "\n"
    "def _control():\n"
    "    with open(CONTROL_PATH, encoding='utf-8') as f:\n"
    "        return json.load(f)\n"
    "\n"
    "\n"
    "def detect_providers(env=None, probe_ollama=True):\n"
    "    _log('detect_providers', {'probe_ollama': probe_ollama, 'env_given': env is not None})\n"
    "    out = []\n"
    "    for name, info in PROVIDERS.items():\n"
    "        available = name == 'claude-cli'\n"
    "        out.append({\n"
    "            'provider': name,\n"
    "            'available': available,\n"
    "            'reason': 'claude on PATH' if available else 'not configured',\n"
    "            'suggested_model': info['suggested_model'],\n"
    "            'api_key_env': info['default_api_key_env'],\n"
    "        })\n"
    "    return out\n"
    "\n"
    "\n"
    "def check_connection(provider, model, base_url=None, api_key_env=None, timeout_seconds=30, auth=None):\n"
    "    _log('check_connection', {'provider': provider, 'model': model, 'base_url': base_url,\n"
    "                              'api_key_env': api_key_env, 'timeout_seconds': timeout_seconds, 'auth': auth})\n"
    "    return _control()['check']\n"
    "\n"
    "\n"
    "def save_config(config_path, provider, model, base_url=None, api_key_env=None, timeout_seconds=None, auth=None):\n"
    "    _log('save_config', {'config_path': str(config_path), 'provider': provider, 'model': model})\n"
    "    from pathlib import Path\n"
    "    p = Path(config_path)\n"
    "    p.parent.mkdir(parents=True, exist_ok=True)\n"
    "    lines = ['[llm]', 'provider = ' + json.dumps(provider), 'model = ' + json.dumps(model)]\n"
    "    for k, v in (('base_url', base_url), ('api_key_env', api_key_env),\n"
    "                 ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
    "        if v is not None:\n"
    "            lines.append(k + ' = ' + json.dumps(v))\n"
    "    p.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
    "\n"
    "\n"
    "def load_config(config_path=None):\n"
    "    _log('load_config', {'config_path': None if config_path is None else str(config_path)})\n"
    "    return _control()['load']\n"
)


CONFIG_TABLE = {
    "provider": "claude-cli",
    "model": "m",
    "base_url": None,
    "api_key_env": None,
    "timeout_seconds": None,
    "auth": "login",
}


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    base = tmp_path_factory.mktemp("init_check_world")
    tool_root = base / "tool_root"
    logs = base / "logs"
    logs.mkdir()
    log_path = logs / "calls.jsonl"
    control_path = logs / "control.json"

    endpoint_dir = tool_root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True)
    source = (
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        + "CONTROL_PATH = " + repr(str(control_path)) + "\n"
        + FAKE_ENDPOINT_BODY
    )
    (endpoint_dir / "llm_endpoint.py").write_text(source, encoding="utf-8")

    slugs = tool_root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")

    import importlib.metadata

    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )

    bindir = base / "bin"
    bindir.mkdir()
    claude = bindir / "claude"
    claude.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    return {
        "tool_root": tool_root,
        "log_path": log_path,
        "control_path": control_path,
        "bindir": bindir,
    }


def set_control(world, load, check):
    world["control_path"].write_text(json.dumps({"load": load, "check": check}), encoding="utf-8")
    world["log_path"].write_text("", encoding="utf-8")


def read_log(world):
    path = world["log_path"]
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def calls_named(world, name):
    return [entry for entry in read_log(world) if entry["call"] == name]


def make_initialised_project(root):
    project = root / "project"
    project.mkdir()
    (project / ".hotdocs-tool.json").write_text(json.dumps({"version": "9.8.7a1"}) + "\n", encoding="utf-8")
    (project / "hotdocs.toml").write_text(
        '[llm]\nprovider = "claude-cli"\nmodel = "m"\nauth = "login"\n', encoding="utf-8"
    )
    return project


def snapshot(root):
    result = {}
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir():
            result[rel] = None
        else:
            result[rel] = p.read_bytes()
    return result


def invoke(world, argv, cwd):
    outputs = []
    inputs = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    def input_fn(prompt=""):
        inputs.append(prompt)
        return ""

    code = hotdocs_init.run(
        argv,
        tool_root=world["tool_root"],
        input_fn=input_fn,
        output_fn=output_fn,
        env={"PATH": str(world["bindir"])},
        cwd=cwd,
    )
    lines = "\n".join(outputs).splitlines()
    return code, lines, inputs


def test_check_connection_ok(world, tmp_path):
    project = make_initialised_project(tmp_path)
    set_control(world, dict(CONFIG_TABLE), {"ok": True, "error": None})
    before = snapshot(project)

    code, lines, inputs = invoke(world, [str(project), "--check"], tmp_path)

    assert "connection ok" in lines
    checks = calls_named(world, "check_connection")
    assert len(checks) == 1
    args = checks[0]["args"]
    assert args["provider"] == "claude-cli"
    assert args["model"] == "m"
    assert args["auth"] == "login"
    assert inputs == []
    assert calls_named(world, "save_config") == []
    assert snapshot(project) == before
    for line in lines:
        assert not line.startswith("hotdocs lint"), line
    assert code == 0


def test_check_connection_failed(world, tmp_path):
    project = make_initialised_project(tmp_path)
    set_control(
        world,
        dict(CONFIG_TABLE),
        {"ok": False, "error": {"category": "auth", "message": "claude command failed (auth)"}},
    )

    code, lines, inputs = invoke(world, [str(project), "--check"], tmp_path)

    assert "connection failed: auth: claude command failed (auth)" in lines
    assert code == 3


def test_check_no_provider(world, tmp_path):
    project = make_initialised_project(tmp_path)
    set_control(world, None, {"ok": True, "error": None})

    code, lines, inputs = invoke(world, [str(project), "--check"], tmp_path)

    assert "missing: a model provider" in lines
    assert "  fix: hotdocs init --reconfigure" in lines
    assert calls_named(world, "check_connection") == []
    assert code == 3


def test_check_not_initialised(world, tmp_path, capsys):
    project = tmp_path / "plain"
    project.mkdir()
    set_control(world, dict(CONFIG_TABLE), {"ok": True, "error": None})
    capsys.readouterr()

    code, lines, inputs = invoke(world, [str(project), "--check"], tmp_path)

    err = capsys.readouterr().err
    assert "not an initialised project: " + str(project) in err
    assert list(project.iterdir()) == []
    assert code == 1


def test_check_with_example_is_usage_error(world, tmp_path):
    project = make_initialised_project(tmp_path)
    set_control(world, dict(CONFIG_TABLE), {"ok": True, "error": None})

    code, lines, inputs = invoke(world, [str(project), "--check", "--example"], tmp_path)

    assert code == 2