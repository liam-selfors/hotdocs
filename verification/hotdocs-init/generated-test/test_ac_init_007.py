# hotdocs-criterion: sha256:7c3876b9b346674a3115b5ffbc972efde02ea81e79efc29de4d0723a8175e153
import importlib.metadata
import inspect
import os
import sys
from pathlib import Path

import pytest

import hotdocs_init


PROVIDER_KEYS = [
    "claude-cli",
    "anthropic",
    "openai",
    "openai-compatible",
    "gemini",
    "ollama",
]

# Built from pieces so the test file itself embeds no secret-shaped string.
PASTED_VALUE = "sk" + "-" + "abc123"


FAKE_ENDPOINT_BODY = (
    "import json\n"
    "import os\n"
    "import tomllib\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'args': {k: repr(v) for k, v in kw.items()}}) + '\\n')\n"
    "\n"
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
    "def detect_providers(env=None, probe_ollama=True):\n"
    "    _log('detect_providers', env_given=env is not None, probe_ollama=probe_ollama)\n"
    "    src = os.environ if env is None else env\n"
    "    out = []\n"
    "    for name, info in PROVIDERS.items():\n"
    "        key = info['default_api_key_env']\n"
    "        available = bool(key) and bool(src.get(key))\n"
    "        out.append({\n"
    "            'provider': name,\n"
    "            'available': available,\n"
    "            'reason': 'key set' if available else 'not configured',\n"
    "            'suggested_model': info['suggested_model'],\n"
    "            'api_key_env': key,\n"
    "        })\n"
    "    return out\n"
    "\n"
    "\n"
    "def check_connection(provider, model, base_url=None, api_key_env=None, timeout_seconds=30, auth=None):\n"
    "    _log('check_connection', provider=provider, model=model, base_url=base_url, api_key_env=api_key_env, timeout_seconds=timeout_seconds, auth=auth)\n"
    "    if provider not in PROVIDERS:\n"
    "        raise ValueError('unknown provider')\n"
    "    if PROVIDERS[provider]['needs_base_url'] and not base_url:\n"
    "        raise ValueError('base_url required')\n"
    "    return {'ok': True, 'error': None}\n"
    "\n"
    "\n"
    "def save_config(config_path, provider, model, base_url=None, api_key_env=None, timeout_seconds=None, auth=None):\n"
    "    _log('save_config', config_path=str(config_path), provider=provider, model=model, base_url=base_url, api_key_env=api_key_env, timeout_seconds=timeout_seconds, auth=auth)\n"
    "    if provider not in PROVIDERS:\n"
    "        raise ValueError('unknown provider')\n"
    "    if not isinstance(model, str) or not model.strip():\n"
    "        raise ValueError('invalid model')\n"
    "    path = Path(config_path)\n"
    "    path.parent.mkdir(parents=True, exist_ok=True)\n"
    "    kept = []\n"
    "    if path.exists():\n"
    "        skipping = False\n"
    "        for line in path.read_text(encoding='utf-8').splitlines():\n"
    "            stripped = line.strip()\n"
    "            if stripped.startswith('['):\n"
    "                skipping = stripped == '[llm]'\n"
    "            if not skipping:\n"
    "                kept.append(line)\n"
    "    lines = ['[llm]', 'provider = ' + json.dumps(provider), 'model = ' + json.dumps(model)]\n"
    "    for name, value in (('base_url', base_url), ('api_key_env', api_key_env), ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
    "        if value is not None:\n"
    "            lines.append(name + ' = ' + json.dumps(value))\n"
    "    text = '\\n'.join(lines) + '\\n'\n"
    "    rest = '\\n'.join(kept).strip()\n"
    "    if rest:\n"
    "        text = text + '\\n' + rest + '\\n'\n"
    "    path.write_text(text, encoding='utf-8')\n"
    "\n"
    "\n"
    "def load_config(config_path=None):\n"
    "    _log('load_config', config_path=str(config_path))\n"
    "    path = Path(config_path) if config_path is not None else Path.cwd() / 'hotdocs.toml'\n"
    "    if not path.is_file():\n"
    "        return None\n"
    "    try:\n"
    "        data = tomllib.loads(path.read_bytes().decode('utf-8'))\n"
    "    except Exception as exc:\n"
    "        raise ValueError('invalid hotdocs.toml') from exc\n"
    "    llm = data.get('llm')\n"
    "    if llm is None:\n"
    "        return None\n"
    "    return {\n"
    "        'provider': llm.get('provider'),\n"
    "        'model': llm.get('model'),\n"
    "        'base_url': llm.get('base_url'),\n"
    "        'api_key_env': llm.get('api_key_env'),\n"
    "        'timeout_seconds': llm.get('timeout_seconds'),\n"
    "        'auth': llm.get('auth'),\n"
    "    }\n"
)


def make_setup(tmp_path):
    tool_root = tmp_path / "toolroot"
    project = tmp_path / "project"
    logdir = tmp_path / "logs"
    for d in (tool_root, project, logdir):
        d.mkdir(parents=True)
    log_path = logdir / "endpoint.log"

    ep_dir = tool_root / "gen" / "llm-endpoint"
    ep_dir.mkdir(parents=True)
    (ep_dir / "llm_endpoint.py").write_text(
        "LOG = " + repr(str(log_path)) + "\n" + FAKE_ENDPOINT_BODY,
        encoding="utf-8",
    )

    slugs = tool_root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")

    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool_root, project, log_path


def snapshot(root):
    result = {}
    for dirpath, dirnames, filenames in os.walk(root):
        rel = os.path.relpath(dirpath, root)
        result[("dir", rel)] = None
        for name in filenames:
            p = Path(dirpath) / name
            result[("file", os.path.relpath(p, root))] = p.read_bytes()
    return result


def base_env():
    env = {"PATH": os.environ.get("PATH", "")}
    return env


def call_run(argv, tool_root, project, env=None):
    outputs = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    def input_fn(prompt=""):
        outputs.append(str(prompt))
        return ""

    code = hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=input_fn,
        output_fn=output_fn,
        env=env if env is not None else base_env(),
        cwd=project,
    )
    return code, outputs


USAGE_CASES = [
    ["--bogus"],
    ["--provider"],
    ["a", "b"],
    ["--provider", "nope"],
    ["--provider=openai", "--model"],
]


@pytest.mark.parametrize("argv", USAGE_CASES, ids=lambda a: " ".join(a))
def test_usage_errors_return_2_and_write_nothing(tmp_path, capsys, argv):
    tool_root, project, _log = make_setup(tmp_path)
    before = snapshot(project)
    code, outputs = call_run(list(argv), tool_root, project)
    captured = capsys.readouterr()
    assert code == 2
    assert snapshot(project) == before
    if argv == ["--provider", "nope"]:
        text = captured.err + "\n" + captured.out + "\n" + "\n".join(outputs)
        for key in PROVIDER_KEYS:
            assert key in text, "the 'nope' message does not list " + key


@pytest.mark.parametrize("value", [PASTED_VALUE, "9X"], ids=["pasted-key", "leading-digit"])
def test_invalid_api_key_env_returns_2_writes_nothing_and_never_echoes(tmp_path, capsys, value):
    tool_root, project, _log = make_setup(tmp_path)
    before = snapshot(project)
    code, outputs = call_run(
        ["--provider", "openai", "--api-key-env", value], tool_root, project
    )
    captured = capsys.readouterr()
    assert code == 2
    assert snapshot(project) == before
    for text in [captured.out, captured.err] + outputs:
        assert PASTED_VALUE not in text


@pytest.mark.parametrize(
    "argv",
    [
        ["--provider", "claude-cli", "--base-url", "http://h"],
        ["--provider", "claude-cli", "--api-key-env", "K"],
        ["--provider", "claude-cli", "--auth", "token"],
        ["--provider", "openai", "--model", "m", "--auth", "login"],
    ],
    ids=lambda a: " ".join(a),
)
def test_provider_flag_conflicts_return_2(tmp_path, capsys, argv):
    tool_root, project, _log = make_setup(tmp_path)
    before = snapshot(project)
    code, _outputs = call_run(list(argv), tool_root, project)
    capsys.readouterr()
    assert code == 2
    assert snapshot(project) == before


@pytest.mark.parametrize(
    "argv",
    [
        ["--provider", "openai-compatible", "--base-url", "http://h"],
        ["--provider", "openai-compatible", "--model", "m"],
    ],
    ids=["no-model", "no-base-url"],
)
def test_openai_compatible_missing_model_or_base_url_returns_2(tmp_path, capsys, argv):
    tool_root, project, _log = make_setup(tmp_path)
    before = snapshot(project)
    code, _outputs = call_run(list(argv), tool_root, project)
    capsys.readouterr()
    assert code == 2
    assert snapshot(project) == before


@pytest.mark.parametrize(
    "shape",
    [
        "provider-yes-dir",
        "yes-provider-dir",
        "dir-provider-yes",
        "eq-provider-yes-dir",
        "yes-eq-provider-dir",
        "dir-yes-eq-provider",
    ],
)
def test_valid_provider_yes_dir_returns_0(tmp_path, capsys, shape):
    tool_root, project, _log = make_setup(tmp_path)
    d = str(project)
    argvs = {
        "provider-yes-dir": ["--provider", "openai", "--yes", d],
        "yes-provider-dir": ["--yes", "--provider", "openai", d],
        "dir-provider-yes": [d, "--provider", "openai", "--yes"],
        "eq-provider-yes-dir": ["--provider=openai", "--yes", d],
        "yes-eq-provider-dir": ["--yes", "--provider=openai", d],
        "dir-yes-eq-provider": [d, "--yes", "--provider=openai"],
    }
    env = base_env()
    env["OPENAI_API_KEY"] = "placeholder-not-a-key"
    code, _outputs = call_run(argvs[shape], tool_root, project, env=env)
    capsys.readouterr()
    assert code == 0


def test_main_signature_and_usage_error(tmp_path, capsys, monkeypatch):
    params = list(inspect.signature(hotdocs_init.main).parameters)
    assert params == ["argv"]

    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(project)
    before = snapshot(project)
    code = hotdocs_init.main(["--bogus"])
    capsys.readouterr()
    assert code == 2
    assert snapshot(project) == before