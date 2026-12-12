# hotdocs-criterion: sha256:d2babb023a227d56591589b1733725edf645abec08c1ec4dc4771723ed0f6278
"""AC-INIT-003: init checks prerequisites after setup and reports each missing
one through output_fn as two lines, never running a command, returning 3."""

import importlib.metadata
import os
import shlex
import stat
import subprocess
from pathlib import Path

import pytest

import hotdocs_init


FAKE_ENDPOINT_BODY_LINES = [
    "import json",
    "import tomllib",
    "from pathlib import Path",
    "",
    "",
    "def _log(name, *args, **kwargs):",
    "    record = [name, [str(a) for a in args], {k: str(v) for k, v in kwargs.items()}]",
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:",
    "        fh.write(json.dumps(record) + '\\n')",
    "",
    "",
    "PROVIDERS = {",
    "    'claude-cli': {'default_base_url': None, 'default_api_key_env': None,",
    "                   'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},",
    "    'anthropic': {'default_base_url': 'https://api.anthropic.com',",
    "                  'default_api_key_env': 'ANTHROPIC_API_KEY',",
    "                  'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},",
    "    'openai': {'default_base_url': 'https://api.openai.com/v1',",
    "               'default_api_key_env': 'OPENAI_API_KEY',",
    "               'needs_base_url': False, 'suggested_model': 'gpt-6-astra'},",
    "    'openai-compatible': {'default_base_url': None, 'default_api_key_env': None,",
    "                          'needs_base_url': True, 'suggested_model': ''},",
    "    'gemini': {'default_base_url': 'https://generativelanguage.googleapis.com',",
    "               'default_api_key_env': 'GEMINI_API_KEY',",
    "               'needs_base_url': False, 'suggested_model': 'gemini-4-argon'},",
    "    'ollama': {'default_base_url': 'http://localhost:11434', 'default_api_key_env': None,",
    "               'needs_base_url': False, 'suggested_model': 'llama3.2'},",
    "}",
    "",
    "",
    "def detect_providers(env=None, probe_ollama=True):",
    "    _log('detect_providers', env=env is not None, probe_ollama=probe_ollama)",
    "    out = []",
    "    for name, info in PROVIDERS.items():",
    "        out.append({",
    "            'provider': name,",
    "            'available': False,",
    "            'reason': 'fake: not available',",
    "            'suggested_model': info['suggested_model'],",
    "            'api_key_env': info['default_api_key_env'],",
    "        })",
    "    return out",
    "",
    "",
    "def check_connection(provider, model, base_url=None, api_key_env=None,",
    "                     timeout_seconds=30, auth=None):",
    "    _log('check_connection', provider, model, base_url=base_url,",
    "         api_key_env=api_key_env, timeout_seconds=timeout_seconds, auth=auth)",
    "    if provider not in PROVIDERS:",
    "        raise ValueError('unknown provider: ' + str(provider))",
    "    if PROVIDERS[provider]['needs_base_url'] and not base_url:",
    "        raise ValueError('base_url required')",
    "    return {'ok': True, 'error': None}",
    "",
    "",
    "def save_config(config_path, provider, model, base_url=None, api_key_env=None,",
    "                timeout_seconds=None, auth=None):",
    "    _log('save_config', config_path, provider, model, base_url=base_url,",
    "         api_key_env=api_key_env, timeout_seconds=timeout_seconds, auth=auth)",
    "    if provider not in PROVIDERS:",
    "        raise ValueError('unknown provider: ' + str(provider))",
    "    path = Path(config_path)",
    "    kept = []",
    "    if path.is_file():",
    "        in_llm = False",
    "        for line in path.read_text(encoding='utf-8').splitlines():",
    "            stripped = line.strip()",
    "            if stripped.startswith('['):",
    "                in_llm = stripped == '[llm]'",
    "            if not in_llm:",
    "                kept.append(line)",
    "    lines = ['[llm]', 'provider = ' + json.dumps(provider), 'model = ' + json.dumps(model)]",
    "    for name, value in (('base_url', base_url), ('api_key_env', api_key_env),",
    "                        ('timeout_seconds', timeout_seconds), ('auth', auth)):",
    "        if value is not None:",
    "            lines.append(name + ' = ' + json.dumps(value))",
    "    if kept:",
    "        lines.append('')",
    "        lines.extend(kept)",
    "    path.parent.mkdir(parents=True, exist_ok=True)",
    "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')",
    "",
    "",
    "def load_config(config_path=None):",
    "    _log('load_config', config_path)",
    "    path = Path(config_path) if config_path is not None else Path('hotdocs.toml')",
    "    if not path.is_file():",
    "        return None",
    "    try:",
    "        data = tomllib.loads(path.read_text(encoding='utf-8'))",
    "    except tomllib.TOMLDecodeError as exc:",
    "        raise ValueError(str(exc))",
    "    llm = data.get('llm')",
    "    if llm is None:",
    "        return None",
    "    out = {}",
    "    for key in ('provider', 'model', 'base_url', 'api_key_env', 'timeout_seconds', 'auth'):",
    "        out[key] = llm.get(key)",
    "    return out",
]


def make_tool_root(base, requirement_lines, endpoint_log):
    tool_root = base / "toolroot"
    endpoint_dir = tool_root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True)
    source = "LOG_PATH = " + repr(str(endpoint_log)) + "\n" + "\n".join(FAKE_ENDPOINT_BODY_LINES) + "\n"
    (endpoint_dir / "llm_endpoint.py").write_text(source, encoding="utf-8")

    slugs = tool_root / "examples" / "slugify" / "specs" / "product" / "slugs.md"
    slugs.parent.mkdir(parents=True)
    slugs.write_text("# Slugs\n\nAn example product spec.\n", encoding="utf-8")

    (tool_root / "requirements.txt").write_text("\n".join(requirement_lines) + "\n", encoding="utf-8")
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool_root


def make_bin(base, name, with_claude, command_log):
    bin_dir = base / name
    bin_dir.mkdir(parents=True)
    names = ["pip", "pip3", "python", "python3"]
    if with_claude:
        names.append("claude")
    for exe in names:
        script = bin_dir / exe
        script.write_text(
            "#!/bin/sh\necho \"$0 $*\" >> " + shlex.quote(str(command_log)) + "\nexit 0\n",
            encoding="utf-8",
        )
        script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return bin_dir


@pytest.fixture
def commands(monkeypatch):
    calls = []

    class RecordingPopen:
        def __init__(self, *args, **kwargs):
            calls.append(("Popen", repr(args)))
            raise OSError("test: running a command is not allowed")

    def recording_system(*args, **kwargs):
        calls.append(("system", repr(args)))
        return 1

    monkeypatch.setattr(subprocess, "Popen", RecordingPopen)
    monkeypatch.setattr(os, "system", recording_system)
    return calls


def run_init(project, tool_root, env, extra_argv):
    outputs = []
    questions = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    def input_fn(prompt=""):
        questions.append(prompt)
        return ""

    code = hotdocs_init.run(
        [str(project)] + list(extra_argv),
        tool_root=str(tool_root),
        input_fn=input_fn,
        output_fn=output_fn,
        env=env,
        cwd=str(project),
    )
    lines = []
    for chunk in outputs:
        lines.extend(chunk.split("\n"))
    return code, lines


def has_consecutive(lines, first, second):
    for i in range(len(lines) - 1):
        if lines[i] == first and lines[i + 1] == second:
            return True
    return False


def installed_requirement():
    return "pytest==" + importlib.metadata.version("pytest")


OLLAMA_ARGS = ["--provider", "ollama", "--model", "llama3.2", "--yes", "--no-test"]
CLAUDE_ARGS = [
    "--provider", "claude-cli", "--model", "claude-sonnet-5",
    "--auth", "login", "--yes", "--no-test",
]


def test_missing_package_reported_returns_3_and_runs_no_command(tmp_path, commands, capsys):
    endpoint_log = tmp_path / "logs" / "endpoint.log"
    endpoint_log.parent.mkdir()
    command_log = tmp_path / "logs" / "commands.log"
    tool_root = make_tool_root(tmp_path, ["pytest==9.2.0", "no-such-pkg-xyz==1.0"], endpoint_log)
    bin_dir = make_bin(tmp_path, "bin", True, command_log)
    project = tmp_path / "proj"
    project.mkdir()

    code, lines = run_init(project, tool_root, {"PATH": str(bin_dir)}, OLLAMA_ARGS)

    assert code == 3, lines
    # The skeleton was created: the config file was saved in the project.
    assert (project / "hotdocs.toml").is_file()
    # No example is involved.
    assert not (project / "specs" / "product" / "slugs.md").exists()

    fix_line = "  fix: pip install -r " + str(tool_root) + "/requirements.txt"
    assert has_consecutive(lines, "missing: no-such-pkg-xyz==1.0", fix_line), lines
    # pytest is installed (whatever its version), so it is never reported.
    assert not any(line.startswith("missing: pytest") for line in lines), lines

    assert commands == []
    assert not command_log.exists()
    assert "missing:" not in capsys.readouterr().err


def test_claude_cli_without_claude_on_path_returns_3(tmp_path, commands, capsys):
    endpoint_log = tmp_path / "logs" / "endpoint.log"
    endpoint_log.parent.mkdir()
    command_log = tmp_path / "logs" / "commands.log"
    tool_root = make_tool_root(tmp_path, [installed_requirement()], endpoint_log)
    bin_dir = make_bin(tmp_path, "bin", False, command_log)
    project = tmp_path / "proj"
    project.mkdir()

    code, lines = run_init(project, tool_root, {"PATH": str(bin_dir)}, CLAUDE_ARGS)

    assert code == 3, lines
    assert has_consecutive(
        lines, "missing: claude on PATH", "  fix: install Claude Code and sign in"
    ), lines
    assert not any(line.startswith("missing: pytest") for line in lines), lines
    assert commands == []
    assert not command_log.exists()
    assert "missing:" not in capsys.readouterr().err


def test_claude_cli_with_executable_claude_on_path_returns_0(tmp_path, commands):
    endpoint_log = tmp_path / "logs" / "endpoint.log"
    endpoint_log.parent.mkdir()
    command_log = tmp_path / "logs" / "commands.log"
    tool_root = make_tool_root(tmp_path, [installed_requirement()], endpoint_log)
    bin_dir = make_bin(tmp_path, "bin", True, command_log)
    project = tmp_path / "proj"
    project.mkdir()

    code, lines = run_init(project, tool_root, {"PATH": str(bin_dir)}, CLAUDE_ARGS)

    assert code == 0, lines
    assert "missing: claude on PATH" not in lines
    assert commands == []
    assert not command_log.exists()


def test_ollama_without_claude_on_path_returns_0(tmp_path, commands):
    endpoint_log = tmp_path / "logs" / "endpoint.log"
    endpoint_log.parent.mkdir()
    command_log = tmp_path / "logs" / "commands.log"
    tool_root = make_tool_root(tmp_path, [installed_requirement()], endpoint_log)
    bin_dir = make_bin(tmp_path, "bin", False, command_log)
    project = tmp_path / "proj"
    project.mkdir()

    code, lines = run_init(project, tool_root, {"PATH": str(bin_dir)}, OLLAMA_ARGS)

    assert code == 0, lines
    assert "missing: claude on PATH" not in lines
    assert commands == []
    assert not command_log.exists()