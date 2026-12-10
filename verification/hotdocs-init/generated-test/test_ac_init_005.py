# hotdocs-criterion: sha256:cecc9156b0ac6b3bbb14c0897c9175e8fb9e27613756ccaad42af87adc15ef5c
"""AC-INIT-005: init tests the connection and saves via save_config."""

import importlib.metadata
import json
import os
from pathlib import Path

import hotdocs_init


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_BODY = (
    "import json\n"
    "import tomllib\n"
    "from pathlib import Path\n"
    "\n"
    "_UNSET = object()\n"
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
    "    'ollama': {'default_base_url': 'http://localhost:11434',\n"
    "               'default_api_key_env': None,\n"
    "               'needs_base_url': False, 'suggested_model': 'llama3.2'},\n"
    "}\n"
    "\n"
    "\n"
    "def _log(fn, data):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'fn': fn, 'data': data}, default=str) + '\\n')\n"
    "\n"
    "\n"
    "def detect_providers(env=None, probe_ollama=True):\n"
    "    _log('detect_providers', {'probe_ollama': probe_ollama})\n"
    "    out = []\n"
    "    for name, p in PROVIDERS.items():\n"
    "        out.append({'provider': name, 'available': name == 'openai',\n"
    "                    'reason': '' if name == 'openai' else 'not configured',\n"
    "                    'suggested_model': p['suggested_model'],\n"
    "                    'api_key_env': p['default_api_key_env']})\n"
    "    return out\n"
    "\n"
    "\n"
    "def check_connection(provider, model, base_url=None, api_key_env=None,\n"
    "                     timeout_seconds=30, auth=None):\n"
    "    _log('check_connection', {'provider': provider, 'model': model,\n"
    "                              'base_url': base_url, 'api_key_env': api_key_env,\n"
    "                              'timeout_seconds': timeout_seconds, 'auth': auth})\n"
    "    if CHECK == 'raise':\n"
    "        raise ValueError('no base_url')\n"
    "    if CHECK == 'auth':\n"
    "        return {'ok': False, 'error': {'category': 'auth', 'message': 'bad'}}\n"
    "    return {'ok': True, 'error': None}\n"
    "\n"
    "\n"
    "def save_config(config_path, provider, model, base_url=_UNSET,\n"
    "                api_key_env=_UNSET, timeout_seconds=_UNSET, auth=_UNSET):\n"
    "    given = {}\n"
    "    for name, value in (('base_url', base_url), ('api_key_env', api_key_env),\n"
    "                        ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
    "        if value is not _UNSET:\n"
    "            given[name] = value\n"
    "    _log('save_config', {'args': [str(config_path), provider, model],\n"
    "                         'kwargs': given})\n"
    "    if SAVE_RAISE:\n"
    "        raise ValueError('nope')\n"
    "    path = Path(config_path)\n"
    "    path.parent.mkdir(parents=True, exist_ok=True)\n"
    "    lines = ['[llm]', 'provider = ' + json.dumps(provider),\n"
    "             'model = ' + json.dumps(model)]\n"
    "    for name, value in given.items():\n"
    "        lines.append(name + ' = ' + json.dumps(value))\n"
    "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
    "\n"
    "\n"
    "def load_config(config_path=None):\n"
    "    _log('load_config', {'config_path': None if config_path is None else str(config_path)})\n"
    "    if config_path is None:\n"
    "        return None\n"
    "    path = Path(config_path)\n"
    "    if not path.is_file():\n"
    "        return None\n"
    "    data = tomllib.loads(path.read_text(encoding='utf-8'))\n"
    "    llm = data.get('llm')\n"
    "    if llm is None:\n"
    "        return None\n"
    "    keys = ('provider', 'model', 'base_url', 'api_key_env', 'timeout_seconds', 'auth')\n"
    "    return {k: llm.get(k) for k in keys}\n"
)


def make_setup(tmp_path, name, check="ok", save_raise=False):
    base = tmp_path / name
    tool = base / "tool"
    project = base / "proj"
    logs = base / "logs"
    for d in (tool, project, logs):
        d.mkdir(parents=True)
    log = logs / "llm_endpoint.log"

    endpoint_dir = tool / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True)
    source = (
        "LOG = " + repr(str(log)) + "\n"
        + "CHECK = " + repr(check) + "\n"
        + "SAVE_RAISE = " + repr(bool(save_raise)) + "\n"
        + FAKE_BODY
    )
    (endpoint_dir / "llm_endpoint.py").write_text(source, encoding="utf-8")

    slugs = tool / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nA slug example.\n", encoding="utf-8")

    (tool / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool, project, log


def read_log(log):
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def calls(log, fn):
    return [entry["data"] for entry in read_log(log) if entry["fn"] == fn]


def no_ask(question):
    raise AssertionError("init asked a question: " + repr(question))


def run_init(tool, project, argv, input_fn=None):
    out = []

    def output_fn(*args, **kwargs):
        out.append(" ".join(str(a) for a in args))

    code = hotdocs_init.run(
        [str(project)] + list(argv),
        tool_root=tool,
        input_fn=input_fn if input_fn is not None else no_ask,
        output_fn=output_fn,
        env={"PATH": os.environ.get("PATH", "")},
        cwd=project,
    )
    return code, "\n".join(out)


def same_path(a, b):
    return Path(a).resolve() == Path(b).resolve()


def test_connection_ok_saves_with_api_key_env_and_asks_nothing(tmp_path, capsys):
    tool, project, log = make_setup(tmp_path, "ok")
    asked = []

    def input_fn(question):
        asked.append(question)
        raise AssertionError("init asked a question: " + repr(question))

    code, out = run_init(
        tool, project,
        ["--provider", "openai", "--model", "m", "--api-key-env", "MY_KEY"],
        input_fn=input_fn,
    )
    capsys.readouterr()
    assert asked == []
    assert "connection ok" in out
    saves = calls(log, "save_config")
    assert len(saves) == 1
    args = saves[0]["args"]
    assert same_path(args[0], project / "hotdocs.toml")
    assert args[1:] == ["openai", "m"]
    assert saves[0]["kwargs"] == {"api_key_env": "MY_KEY"}


def _interactive_run(tmp_path, name, answer):
    tool, project, log = make_setup(tmp_path, name, check="auth")
    questions = []

    def input_fn(question):
        questions.append(question)
        if len(questions) > 50:
            raise AssertionError("too many questions: " + repr(questions))
        if "Save anyway?" in question:
            return answer
        return ""

    code, out = run_init(tool, project, [], input_fn=input_fn)
    return tool, project, log, questions, out


def test_failed_connection_save_anyway_n_then_y(tmp_path, capsys):
    _, project1, log1, questions1, out1 = _interactive_run(tmp_path, "run-n", "n")
    err1 = capsys.readouterr().err
    _, project2, log2, questions2, out2 = _interactive_run(tmp_path, "run-y", "y")
    err2 = capsys.readouterr().err

    assert "connection failed: auth: bad" in out1 + "\n" + err1
    assert "connection failed: auth: bad" in out2 + "\n" + err2
    assert "Save anyway? [y/N] " in questions1
    assert "Save anyway? [y/N] " in questions2

    assert calls(log1, "save_config") == []
    assert not (project1 / "hotdocs.toml").exists()
    saves2 = calls(log2, "save_config")
    assert len(saves2) == 1
    assert same_path(saves2[0]["args"][0], project2 / "hotdocs.toml")


def test_value_error_from_check_connection_printed_as_invalid(tmp_path, capsys):
    tool, project, log = make_setup(tmp_path, "raise", check="raise")
    code, out = run_init(tool, project, ["--provider", "openai", "--model", "m", "--yes"])
    err = capsys.readouterr().err
    assert len(calls(log, "check_connection")) >= 1
    assert "connection failed: invalid: no base_url" in out + "\n" + err


def test_value_error_from_save_config_goes_to_stderr_and_keeps_exit_code(tmp_path, capsys):
    argv = ["--provider", "openai", "--model", "m", "--api-key-env", "MY_KEY"]

    tool_b, project_b, log_b = make_setup(tmp_path, "baseline")
    baseline_code, _ = run_init(tool_b, project_b, argv)
    capsys.readouterr()
    assert len(calls(log_b, "save_config")) == 1

    tool, project, log = make_setup(tmp_path, "savefail", save_raise=True)
    code, out = run_init(tool, project, argv)
    err = capsys.readouterr().err
    assert "could not save: nope" in err
    assert len(calls(log, "save_config")) == 1
    assert not (project / "hotdocs.toml").exists()
    assert isinstance(code, int)
    assert code == baseline_code


def test_no_test_never_calls_check_connection(tmp_path, capsys):
    tool, project, log = make_setup(tmp_path, "notest")
    code, out = run_init(
        tool, project, ["--provider", "openai", "--model", "m", "--no-test", "--yes"]
    )
    capsys.readouterr()
    assert calls(log, "check_connection") == []


def test_auth_flag_reaches_check_connection_and_save_config(tmp_path, capsys):
    tool, project, log = make_setup(tmp_path, "claudecli")
    code, out = run_init(
        tool, project,
        ["--provider", "claude-cli", "--model", "m", "--auth", "login", "--yes"],
    )
    capsys.readouterr()
    checks = calls(log, "check_connection")
    assert len(checks) == 1
    assert checks[0]["auth"] == "login"
    saves = calls(log, "save_config")
    assert len(saves) == 1
    args = saves[0]["args"]
    assert same_path(args[0], project / "hotdocs.toml")
    assert args[1:] == ["claude-cli", "m"]
    assert saves[0]["kwargs"] == {"auth": "login"}