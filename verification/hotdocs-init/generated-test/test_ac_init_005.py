# hotdocs-criterion: sha256:6123d84310d032d6579a95c3f292b918816197aa37b11a8fc609831fd2a23a03
import importlib.metadata
import json
import os
from pathlib import Path

import hotdocs_init


SAVE_NAMES = ["config_path", "provider", "model", "base_url", "api_key_env", "timeout_seconds", "auth"]
CHECK_NAMES = ["provider", "model", "base_url", "api_key_env", "timeout_seconds", "auth"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _fake_llm_endpoint_source(log_path, check_mode, save_mode):
    lines = [
        "import json",
        "import tomllib",
        "from pathlib import Path",
        "",
        "LOG = " + repr(str(log_path)),
        "CHECK_MODE = " + repr(check_mode),
        "SAVE_MODE = " + repr(save_mode),
        "",
        "PROVIDERS = {",
        "    'claude-cli': {'default_base_url': None, 'default_api_key_env': None, 'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},",
        "    'anthropic': {'default_base_url': 'https://api.anthropic.com', 'default_api_key_env': 'ANTHROPIC_API_KEY', 'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},",
        "    'openai': {'default_base_url': 'https://api.openai.com/v1', 'default_api_key_env': 'OPENAI_API_KEY', 'needs_base_url': False, 'suggested_model': 'gpt-6-astra'},",
        "    'openai-compatible': {'default_base_url': None, 'default_api_key_env': None, 'needs_base_url': True, 'suggested_model': ''},",
        "    'gemini': {'default_base_url': 'https://generativelanguage.googleapis.com', 'default_api_key_env': 'GEMINI_API_KEY', 'needs_base_url': False, 'suggested_model': 'gemini-4-argon'},",
        "    'ollama': {'default_base_url': 'http://localhost:11434', 'default_api_key_env': None, 'needs_base_url': False, 'suggested_model': 'llama3.2'},",
        "}",
        "",
        "",
        "def _log(fn, values):",
        "    with open(LOG, 'a', encoding='utf-8') as fh:",
        "        fh.write(json.dumps({'fn': fn, 'values': values}, default=str) + '\\n')",
        "",
        "",
        "def detect_providers(env=None, probe_ollama=True):",
        "    _log('detect_providers', {'probe_ollama': probe_ollama})",
        "    out = []",
        "    for name, info in PROVIDERS.items():",
        "        out.append({",
        "            'provider': name,",
        "            'available': name == 'openai',",
        "            'reason': 'ready' if name == 'openai' else 'not set up',",
        "            'suggested_model': info['suggested_model'],",
        "            'api_key_env': info['default_api_key_env'],",
        "        })",
        "    return out",
        "",
        "",
        "def check_connection(provider, model, base_url=None, api_key_env=None, timeout_seconds=30, auth=None):",
        "    _log('check_connection', {'provider': provider, 'model': model, 'base_url': base_url,",
        "         'api_key_env': api_key_env, 'timeout_seconds': timeout_seconds, 'auth': auth})",
        "    if CHECK_MODE == 'raise':",
        "        raise ValueError('no base_url')",
        "    if CHECK_MODE == 'fail':",
        "        return {'ok': False, 'error': {'category': 'auth', 'message': 'bad'}}",
        "    return {'ok': True, 'error': None}",
        "",
        "",
        "def save_config(config_path, provider, model, base_url=None, api_key_env=None, timeout_seconds=None, auth=None):",
        "    _log('save_config', {'config_path': str(config_path), 'provider': provider, 'model': model,",
        "         'base_url': base_url, 'api_key_env': api_key_env, 'timeout_seconds': timeout_seconds, 'auth': auth})",
        "    if SAVE_MODE == 'raise':",
        "        raise ValueError('nope')",
        "    path = Path(config_path)",
        "    path.parent.mkdir(parents=True, exist_ok=True)",
        "    out = ['[llm]', 'provider = ' + json.dumps(provider), 'model = ' + json.dumps(model)]",
        "    for key, value in (('base_url', base_url), ('api_key_env', api_key_env),",
        "                       ('timeout_seconds', timeout_seconds), ('auth', auth)):",
        "        if value is not None:",
        "            out.append(key + ' = ' + json.dumps(value))",
        "    path.write_text('\\n'.join(out) + '\\n', encoding='utf-8')",
        "",
        "",
        "def load_config(config_path=None):",
        "    _log('load_config', {'config_path': None if config_path is None else str(config_path)})",
        "    path = Path('hotdocs.toml') if config_path is None else Path(config_path)",
        "    if not path.is_file():",
        "        return None",
        "    try:",
        "        data = tomllib.loads(path.read_text(encoding='utf-8'))",
        "    except Exception as exc:",
        "        raise ValueError(str(exc))",
        "    llm = data.get('llm')",
        "    if llm is None:",
        "        return None",
        "    return {",
        "        'provider': llm.get('provider'),",
        "        'model': llm.get('model'),",
        "        'base_url': llm.get('base_url'),",
        "        'api_key_env': llm.get('api_key_env'),",
        "        'timeout_seconds': llm.get('timeout_seconds'),",
        "        'auth': llm.get('auth'),",
        "    }",
        "",
    ]
    return "\n".join(lines)


def _make_tool_root(tool, log_path, check_mode, save_mode):
    endpoint = tool / "gen" / "llm-endpoint"
    endpoint.mkdir(parents=True)
    (endpoint / "llm_endpoint.py").write_text(
        _fake_llm_endpoint_source(log_path, check_mode, save_mode), encoding="utf-8"
    )
    slugs = tool / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")
    (tool / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool / "pyproject.toml").write_text(
        "[project]\n" + "name = " + json.dumps("hotdocs") + "\n" + "version = " + json.dumps("9.8.7a1") + "\n",
        encoding="utf-8",
    )


def _read_log(log_path):
    if not log_path.is_file():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _calls(log, fn):
    return [entry["values"] for entry in log if entry["fn"] == fn]


def _invoke(tmp_path, capsys, name, argv_extra, check_mode, save_mode="ok", answers=None):
    base = tmp_path / name
    proj = base / "proj"
    proj.mkdir(parents=True)
    tool = base / "tool"
    logs = base / "logs"
    logs.mkdir()
    log_path = logs / "calls.log"
    _make_tool_root(tool, log_path, check_mode, save_mode)

    prompts = []
    out = []

    def input_fn(prompt=""):
        prompts.append(prompt)
        if len(prompts) > 200:
            raise RuntimeError("too many questions")
        if answers:
            for key, value in answers.items():
                if str(prompt).startswith(key):
                    return value
        return ""

    def output_fn(*args, **kwargs):
        out.append(" ".join(str(a) for a in args))

    capsys.readouterr()
    code = hotdocs_init.run(
        [str(proj)] + list(argv_extra),
        tool_root=tool,
        input_fn=input_fn,
        output_fn=output_fn,
        env={"PATH": os.environ.get("PATH", "")},
        cwd=proj,
    )
    captured = capsys.readouterr()
    return {
        "code": code,
        "proj": proj,
        "prompts": prompts,
        "out": out,
        "stdout": captured.out,
        "stderr": captured.err,
        "log": _read_log(log_path),
    }


def _all_text(result):
    return "\n".join(result["out"]) + "\n" + result["stdout"] + "\n" + result["stderr"]


def _same_path(a, b):
    return Path(a).resolve() == Path(b).resolve()


def test_connection_ok_saves_with_api_key_env_only_and_asks_nothing(tmp_path, capsys):
    r = _invoke(
        tmp_path, capsys, "ok",
        ["--provider", "openai", "--model", "m", "--api-key-env", "MY_KEY"],
        check_mode="ok",
    )
    assert any("connection ok" in line for line in r["out"]) or "connection ok" in r["stdout"]
    assert r["prompts"] == []
    saves = _calls(r["log"], "save_config")
    assert len(saves) == 1
    s = saves[0]
    assert _same_path(s["config_path"], r["proj"] / "hotdocs.toml")
    assert s["provider"] == "openai"
    assert s["model"] == "m"
    assert s["api_key_env"] == "MY_KEY"
    assert s["base_url"] is None
    assert s["timeout_seconds"] is None
    assert s["auth"] is None
    assert len(_calls(r["log"], "check_connection")) >= 1


def test_connection_failed_interactive_no_then_yes(tmp_path, capsys):
    r1 = _invoke(
        tmp_path, capsys, "fail-n", [], check_mode="fail",
        answers={"Save anyway? [y/N]": "n"},
    )
    assert "connection failed: auth: bad" in _all_text(r1)
    assert "Save anyway? [y/N] " in r1["prompts"]
    assert _calls(r1["log"], "save_config") == []
    assert not (r1["proj"] / "hotdocs.toml").exists()

    r2 = _invoke(
        tmp_path, capsys, "fail-y", [], check_mode="fail",
        answers={"Save anyway? [y/N]": "y"},
    )
    assert "connection failed: auth: bad" in _all_text(r2)
    assert "Save anyway? [y/N] " in r2["prompts"]
    saves = _calls(r2["log"], "save_config")
    assert len(saves) == 1
    assert _same_path(saves[0]["config_path"], r2["proj"] / "hotdocs.toml")
    assert (r2["proj"] / "hotdocs.toml").is_file()


def test_check_connection_value_error_printed_as_invalid(tmp_path, capsys):
    r = _invoke(
        tmp_path, capsys, "raise",
        ["--provider", "openai", "--model", "m"],
        check_mode="raise",
    )
    assert "connection failed: invalid: no base_url" in _all_text(r)


def test_save_config_value_error_goes_to_stderr_and_exit_code_unchanged(tmp_path, capsys):
    argv = ["--provider", "openai", "--model", "m"]
    good = _invoke(tmp_path, capsys, "save-ok", argv, check_mode="ok", save_mode="ok")
    bad = _invoke(tmp_path, capsys, "save-bad", argv, check_mode="ok", save_mode="raise")
    assert "could not save: nope" in bad["stderr"]
    assert len(_calls(bad["log"], "save_config")) == 1
    assert not (bad["proj"] / "hotdocs.toml").exists()
    assert isinstance(bad["code"], int)
    assert bad["code"] == good["code"]


def test_no_test_never_calls_check_connection(tmp_path, capsys):
    r = _invoke(
        tmp_path, capsys, "no-test",
        ["--provider", "openai", "--model", "m", "--no-test"],
        check_mode="ok",
    )
    assert _calls(r["log"], "check_connection") == []


def test_auth_reaches_check_connection_and_save_config(tmp_path, capsys):
    r = _invoke(
        tmp_path, capsys, "auth",
        ["--provider", "claude-cli", "--model", "m", "--auth", "login", "--yes"],
        check_mode="ok",
    )
    checks = _calls(r["log"], "check_connection")
    assert len(checks) >= 1
    assert checks[0]["auth"] == "login"
    saves = _calls(r["log"], "save_config")
    assert len(saves) == 1
    s = saves[0]
    assert _same_path(s["config_path"], r["proj"] / "hotdocs.toml")
    assert s["provider"] == "claude-cli"
    assert s["model"] == "m"
    assert s["auth"] == "login"
    assert s["base_url"] is None
    assert s["api_key_env"] is None
    assert s["timeout_seconds"] is None