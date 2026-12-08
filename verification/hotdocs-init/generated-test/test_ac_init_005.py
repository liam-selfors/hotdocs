# hotdocs-criterion: sha256:99c0fb891f0ea259973d5654a6fe3197385f33b8d0639212e679c1c756a7fa56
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
    "_NOT_GIVEN = object()\n"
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
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry, default=str) + '\\n')\n"
    "\n"
    "\n"
    "def detect_providers(env=None, probe_ollama=True):\n"
    "    _log({'fn': 'detect_providers', 'probe_ollama': probe_ollama})\n"
    "    result = []\n"
    "    for name, info in PROVIDERS.items():\n"
    "        available = name == 'openai'\n"
    "        result.append({\n"
    "            'provider': name,\n"
    "            'available': available,\n"
    "            'reason': 'fake: available' if available else 'fake: unavailable',\n"
    "            'suggested_model': info['suggested_model'],\n"
    "            'api_key_env': info['default_api_key_env'],\n"
    "        })\n"
    "    return result\n"
    "\n"
    "\n"
    "def check_connection(provider, model, base_url=None, api_key_env=None, timeout_seconds=30, auth=None):\n"
    "    _log({'fn': 'check_connection', 'provider': provider, 'model': model, 'base_url': base_url,\n"
    "          'api_key_env': api_key_env, 'timeout_seconds': timeout_seconds, 'auth': auth})\n"
    "    if CHECK_MODE == 'raise':\n"
    "        raise ValueError('no base_url')\n"
    "    if CHECK_MODE == 'fail_auth':\n"
    "        return {'ok': False, 'error': {'category': 'auth', 'message': 'bad'}}\n"
    "    return {'ok': True, 'error': None}\n"
    "\n"
    "\n"
    "def save_config(config_path, provider, model, base_url=_NOT_GIVEN, api_key_env=_NOT_GIVEN,\n"
    "                timeout_seconds=_NOT_GIVEN, auth=_NOT_GIVEN):\n"
    "    given = {}\n"
    "    for name, value in (('base_url', base_url), ('api_key_env', api_key_env),\n"
    "                        ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
    "        if value is not _NOT_GIVEN:\n"
    "            given[name] = value\n"
    "    _log({'fn': 'save_config', 'config_path': str(config_path), 'provider': provider,\n"
    "          'model': model, 'keywords': given})\n"
    "    if SAVE_MODE == 'raise':\n"
    "        raise ValueError('nope')\n"
    "    path = Path(config_path)\n"
    "    path.parent.mkdir(parents=True, exist_ok=True)\n"
    "    lines = ['[llm]', 'provider = ' + json.dumps(provider), 'model = ' + json.dumps(model)]\n"
    "    for name, value in given.items():\n"
    "        if value is None:\n"
    "            continue\n"
    "        lines.append(name + ' = ' + json.dumps(value))\n"
    "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
    "\n"
    "\n"
    "def load_config(config_path=None):\n"
    "    _log({'fn': 'load_config', 'config_path': None if config_path is None else str(config_path)})\n"
    "    if config_path is None:\n"
    "        return None\n"
    "    path = Path(config_path)\n"
    "    if not path.is_file():\n"
    "        return None\n"
    "    try:\n"
    "        data = tomllib.loads(path.read_bytes().decode('utf-8'))\n"
    "    except Exception as exc:\n"
    "        raise ValueError(str(exc))\n"
    "    llm = data.get('llm')\n"
    "    if llm is None:\n"
    "        return None\n"
    "    out = {}\n"
    "    for key in ('provider', 'model', 'base_url', 'api_key_env', 'timeout_seconds', 'auth'):\n"
    "        out[key] = llm.get(key)\n"
    "    return out\n"
)


def make_tool_root(root, log_path, check_mode="ok", save_mode="ok"):
    root.mkdir(parents=True)
    llm_dir = root / "gen" / "llm-endpoint"
    llm_dir.mkdir(parents=True)
    source = (
        "LOG = " + repr(str(log_path)) + "\n"
        + "CHECK_MODE = " + repr(check_mode) + "\n"
        + "SAVE_MODE = " + repr(save_mode) + "\n"
        + FAKE_BODY
    )
    (llm_dir / "llm_endpoint.py").write_text(source, encoding="utf-8")
    slugs = root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nA fake example product spec.\n", encoding="utf-8")
    (root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return root


def read_log(log_path, fn=None):
    if not Path(log_path).is_file():
        return []
    entries = []
    for line in Path(log_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            if fn is None or entry["fn"] == fn:
                entries.append(entry)
    return entries


def setup(tmp_path, name, check_mode="ok", save_mode="ok"):
    base = tmp_path / name
    base.mkdir()
    log_path = base / "calls.log"
    tool = make_tool_root(base / "tool", log_path, check_mode=check_mode, save_mode=save_mode)
    project = base / "proj"
    project.mkdir()
    home = base / "home"
    home.mkdir()
    return tool, project, log_path, home


def invoke(tool, project, home, args, answer=None):
    out = []
    asked = []

    def output_fn(*a, **k):
        out.append(" ".join(str(x) for x in a))

    def input_fn(prompt=""):
        asked.append(prompt)
        if len(asked) > 60:
            raise RuntimeError("too many questions")
        if answer is None:
            return ""
        return answer(prompt)

    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(home)}
    code = hotdocs_init.run(
        [str(project)] + list(args),
        tool_root=tool,
        input_fn=input_fn,
        output_fn=output_fn,
        env=env,
        cwd=project,
    )
    return code, out, asked


def same_path(a, b):
    return Path(a).resolve() == Path(b).resolve()


def test_connection_ok_saves_with_only_given_keywords_and_asks_nothing(tmp_path):
    tool, project, log_path, home = setup(tmp_path, "a")
    code, out, asked = invoke(
        tool, project, home,
        ["--provider", "openai", "--model", "m", "--api-key-env", "MY_KEY"],
    )
    assert isinstance(code, int)
    assert asked == []
    assert any("connection ok" in line for line in out), out
    saves = read_log(log_path, "save_config")
    assert len(saves) == 1, saves
    s = saves[0]
    assert same_path(s["config_path"], project / "hotdocs.toml")
    assert s["provider"] == "openai"
    assert s["model"] == "m"
    assert s["keywords"] == {"api_key_env": "MY_KEY"}
    assert "base_url" not in s["keywords"]
    assert "timeout_seconds" not in s["keywords"]


def test_failed_connection_interactive_no_then_yes(tmp_path, capsys):
    # First run: answer "n" to "Save anyway? [y/N]".
    tool1, project1, log1, home1 = setup(tmp_path, "first", check_mode="fail_auth")

    def answer_n(prompt):
        return "n" if prompt.startswith("Save anyway? [y/N]") else ""

    code1, out1, asked1 = invoke(tool1, project1, home1, [], answer=answer_n)
    captured1 = capsys.readouterr()
    text1 = "\n".join(out1) + "\n" + captured1.out + "\n" + captured1.err
    assert "Save anyway? [y/N] " in asked1, asked1
    assert "connection failed: auth: bad" in text1
    assert read_log(log1, "save_config") == []
    assert not (project1 / "hotdocs.toml").exists()

    # Second run in a fresh directory and tool root: answer "y".
    tool2, project2, log2, home2 = setup(tmp_path, "second", check_mode="fail_auth")

    def answer_y(prompt):
        return "y" if prompt.startswith("Save anyway? [y/N]") else ""

    code2, out2, asked2 = invoke(tool2, project2, home2, [], answer=answer_y)
    captured2 = capsys.readouterr()
    text2 = "\n".join(out2) + "\n" + captured2.out + "\n" + captured2.err
    assert "Save anyway? [y/N] " in asked2, asked2
    assert "connection failed: auth: bad" in text2
    saves2 = read_log(log2, "save_config")
    assert len(saves2) == 1, saves2
    assert same_path(saves2[0]["config_path"], project2 / "hotdocs.toml")


def test_value_error_from_check_connection_printed_as_invalid(tmp_path, capsys):
    tool, project, log_path, home = setup(tmp_path, "c", check_mode="raise")
    code, out, asked = invoke(tool, project, home, ["--provider", "openai", "--model", "m"])
    captured = capsys.readouterr()
    text = "\n".join(out) + "\n" + captured.out + "\n" + captured.err
    assert isinstance(code, int)
    assert len(read_log(log_path, "check_connection")) >= 1
    assert "connection failed: invalid: no base_url" in text


def test_save_config_value_error_goes_to_stderr_and_does_not_change_exit(tmp_path, capsys):
    # Baseline: save succeeds.
    tool_ok, project_ok, log_ok, home_ok = setup(tmp_path, "ok")
    code_ok, _, _ = invoke(tool_ok, project_ok, home_ok,
                           ["--provider", "openai", "--model", "m", "--api-key-env", "MY_KEY"])
    capsys.readouterr()
    assert len(read_log(log_ok, "save_config")) == 1

    # Same run, save raises ValueError("nope").
    tool_bad, project_bad, log_bad, home_bad = setup(tmp_path, "bad", save_mode="raise")
    code_bad, out_bad, _ = invoke(tool_bad, project_bad, home_bad,
                                  ["--provider", "openai", "--model", "m", "--api-key-env", "MY_KEY"])
    captured = capsys.readouterr()
    assert "could not save: nope" in captured.err
    assert len(read_log(log_bad, "save_config")) == 1
    assert not (project_bad / "hotdocs.toml").exists()
    assert isinstance(code_bad, int)
    assert code_bad == code_ok


def test_no_test_never_calls_check_connection(tmp_path):
    tool, project, log_path, home = setup(tmp_path, "e")
    code, out, asked = invoke(tool, project, home,
                              ["--provider", "openai", "--model", "m", "--no-test"])
    assert isinstance(code, int)
    assert read_log(log_path, "check_connection") == []


def test_auth_reaches_check_connection_and_save_config(tmp_path):
    tool, project, log_path, home = setup(tmp_path, "f")
    code, out, asked = invoke(tool, project, home,
                              ["--provider", "claude-cli", "--model", "m", "--auth", "login", "--yes"])
    assert isinstance(code, int)
    checks = read_log(log_path, "check_connection")
    assert len(checks) >= 1, checks
    assert checks[-1]["auth"] == "login"
    assert checks[-1]["provider"] == "claude-cli"
    saves = read_log(log_path, "save_config")
    assert len(saves) == 1, saves
    s = saves[0]
    assert same_path(s["config_path"], project / "hotdocs.toml")
    assert s["provider"] == "claude-cli"
    assert s["model"] == "m"
    assert s["keywords"] == {"auth": "login"}