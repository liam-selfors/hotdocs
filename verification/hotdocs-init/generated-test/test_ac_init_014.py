# hotdocs-criterion: sha256:94cf6529fa7bdc3b5e676abe874a10b9d24a6218be218ec2cdababfcaf9c10b7
import importlib.metadata
import json
import os
import stat
from pathlib import Path

import hotdocs_init


FIX_LINE = "  fix: hotdocs init --check --model <name>, or set model in the [llm] table of hotdocs.toml"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _fake_llm_endpoint_source(log_path, config):
    src = ""
    src += "import json\n"
    src += "LOG = " + repr(str(log_path)) + "\n"
    src += "CONFIG = json.loads(" + repr(json.dumps(config)) + ")\n"
    src += "\n"
    src += "def _log(name, **kw):\n"
    src += "    entry = dict(kw)\n"
    src += "    entry['call'] = name\n"
    src += "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    src += "        f.write(json.dumps(entry) + '\\n')\n"
    src += "\n"
    src += "PROVIDERS = {\n"
    src += "    'claude-cli': {'default_base_url': None, 'default_api_key_env': None, 'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},\n"
    src += "    'anthropic': {'default_base_url': 'https://api.anthropic.com', 'default_api_key_env': 'ANTHROPIC_API_KEY', 'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},\n"
    src += "    'openai': {'default_base_url': 'https://api.openai.com/v1', 'default_api_key_env': 'OPENAI_API_KEY', 'needs_base_url': False, 'suggested_model': 'gpt-6-astra'},\n"
    src += "    'openai-compatible': {'default_base_url': None, 'default_api_key_env': None, 'needs_base_url': True, 'suggested_model': ''},\n"
    src += "    'gemini': {'default_base_url': 'https://generativelanguage.googleapis.com', 'default_api_key_env': 'GEMINI_API_KEY', 'needs_base_url': False, 'suggested_model': 'gemini-4-argon'},\n"
    src += "    'ollama': {'default_base_url': 'http://localhost:11434', 'default_api_key_env': None, 'needs_base_url': False, 'suggested_model': 'llama3.2'},\n"
    src += "}\n"
    src += "\n"
    src += "def detect_providers(env=None, probe_ollama=True):\n"
    src += "    _log('detect_providers', probe_ollama=probe_ollama)\n"
    src += "    out = []\n"
    src += "    for name, info in PROVIDERS.items():\n"
    src += "        out.append({'provider': name, 'available': name == 'claude-cli', 'reason': 'fake', 'suggested_model': info['suggested_model'], 'api_key_env': info['default_api_key_env']})\n"
    src += "    return out\n"
    src += "\n"
    src += "def check_connection(provider, model, base_url=None, api_key_env=None, timeout_seconds=30, auth=None):\n"
    src += "    _log('check_connection', provider=provider, model=model, base_url=base_url, api_key_env=api_key_env, timeout_seconds=timeout_seconds, auth=auth)\n"
    src += "    return {'ok': True, 'error': None}\n"
    src += "\n"
    src += "def save_config(config_path, provider, model, base_url=None, api_key_env=None, timeout_seconds=None, auth=None):\n"
    src += "    _log('save_config', config_path=str(config_path), provider=provider, model=model)\n"
    src += "    import pathlib\n"
    src += "    p = pathlib.Path(config_path)\n"
    src += "    p.parent.mkdir(parents=True, exist_ok=True)\n"
    src += "    lines = ['[llm]', 'provider = ' + json.dumps(provider), 'model = ' + json.dumps(model)]\n"
    src += "    for k, v in (('base_url', base_url), ('api_key_env', api_key_env), ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
    src += "        if v is not None:\n"
    src += "            lines.append(k + ' = ' + json.dumps(v))\n"
    src += "    p.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
    src += "\n"
    src += "def load_config(config_path=None):\n"
    src += "    _log('load_config', config_path=None if config_path is None else str(config_path))\n"
    src += "    if CONFIG is None:\n"
    src += "        return None\n"
    src += "    return dict(CONFIG)\n"
    return src


def _setup(base, model):
    base.mkdir(parents=True, exist_ok=True)
    tool_root = base / "tool"
    project = base / "proj"
    logs = base / "logs"
    bindir = base / "bin"
    for d in (tool_root, project, logs, bindir):
        d.mkdir(parents=True, exist_ok=True)
    log_path = logs / "llm_endpoint.log"

    config = {
        "provider": "claude-cli",
        "model": model,
        "base_url": None,
        "api_key_env": None,
        "timeout_seconds": None,
        "auth": "login",
    }
    ep = tool_root / "gen" / "llm-endpoint"
    ep.mkdir(parents=True)
    (ep / "llm_endpoint.py").write_text(
        _fake_llm_endpoint_source(log_path, config), encoding="utf-8"
    )
    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    slugs = tool_root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n", encoding="utf-8")

    # A project where init has already run.
    (project / ".hotdocs-tool.json").write_text(
        json.dumps({"tool_version": "9.8.7a1"}) + "\n", encoding="utf-8"
    )
    toml_lines = ["[llm]", 'provider = "claude-cli"']
    if model is not None:
        toml_lines.append("model = " + json.dumps(model))
    toml_lines.append('auth = "login"')
    (project / "hotdocs.toml").write_text("\n".join(toml_lines) + "\n", encoding="utf-8")

    claude = bindir / "claude"
    claude.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH | stat.S_IRUSR)

    env = {"PATH": str(bindir)}
    return tool_root, project, log_path, env


def _calls(log_path, name):
    if not log_path.exists():
        return []
    out = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        if entry.get("call") == name:
            out.append(entry)
    return out


def _invoke(argv, tool_root, project, env):
    printed = []
    asked = []

    def output_fn(*args, **kwargs):
        printed.append(" ".join(str(a) for a in args))

    def input_fn(prompt=""):
        asked.append(prompt)
        return ""

    code = hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=input_fn,
        output_fn=output_fn,
        env=env,
        cwd=project,
    )
    lines = "\n".join(printed).splitlines()
    return code, lines, asked


def test_ac_init_014_check_without_model_then_with_model(tmp_path):
    tool_root, project, log_path, env = _setup(tmp_path / "s1", None)

    code, lines, asked = _invoke([str(project), "--check"], tool_root, project, env)
    assert "missing: a model" in lines, lines
    assert FIX_LINE in lines, lines
    assert _calls(log_path, "check_connection") == []
    assert code == 3
    assert asked == []

    code, lines, asked = _invoke(
        [str(project), "--check", "--model", "m2"], tool_root, project, env
    )
    assert "connection ok" in lines, lines
    calls = _calls(log_path, "check_connection")
    assert len(calls) == 1, calls
    assert calls[0]["provider"] == "claude-cli"
    assert calls[0]["model"] == "m2"
    assert calls[0]["auth"] == "login"
    assert code == 0
    assert asked == []


def test_ac_init_014_model_flag_overrides_configured_model(tmp_path):
    tool_root, project, log_path, env = _setup(tmp_path / "s2", "m")

    code, lines, asked = _invoke(
        [str(project), "--check", "--model=m2"], tool_root, project, env
    )
    calls = _calls(log_path, "check_connection")
    assert len(calls) == 1, calls
    assert calls[0]["model"] == "m2"
    assert code == 0