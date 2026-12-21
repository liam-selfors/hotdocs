# hotdocs-criterion: sha256:7b71da124aed7c8d7de6493cd4abe92249c390a28efd31c9c85e9dc0eb8c4b3e
import importlib.metadata
import inspect
import os
from pathlib import Path

import pytest

import hotdocs_init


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
        "suggested_model": "gpt-6-astra",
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


def _fake_endpoint_source(log_path):
    return (
        "import json\n"
        "import tomllib\n"
        "from pathlib import Path\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "PROVIDERS = " + repr(PROVIDERS) + "\n"
        "\n"
        "\n"
        "def _log(name, args):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': name, 'args': args}, default=str) + '\\n')\n"
        "\n"
        "\n"
        "def detect_providers(env=None, probe_ollama=True):\n"
        "    _log('detect_providers', {'env_given': env is not None, 'probe_ollama': probe_ollama})\n"
        "    result = []\n"
        "    for name, info in PROVIDERS.items():\n"
        "        result.append({\n"
        "            'provider': name,\n"
        "            'available': True,\n"
        "            'reason': '',\n"
        "            'suggested_model': info['suggested_model'],\n"
        "            'api_key_env': info['default_api_key_env'],\n"
        "        })\n"
        "    return result\n"
        "\n"
        "\n"
        "def check_connection(provider, model, base_url=None, api_key_env=None,\n"
        "                     timeout_seconds=30, auth=None):\n"
        "    _log('check_connection', {'provider': provider, 'model': model,\n"
        "         'base_url': base_url, 'api_key_env': api_key_env,\n"
        "         'timeout_seconds': timeout_seconds, 'auth': auth})\n"
        "    if provider not in PROVIDERS:\n"
        "        raise ValueError('unknown provider')\n"
        "    if PROVIDERS[provider]['needs_base_url'] and not base_url:\n"
        "        raise ValueError('base_url required')\n"
        "    return {'ok': True, 'error': None}\n"
        "\n"
        "\n"
        "def save_config(config_path, provider, model, base_url=None, api_key_env=None,\n"
        "                timeout_seconds=None, auth=None):\n"
        "    _log('save_config', {'config_path': str(config_path), 'provider': provider,\n"
        "         'model': model, 'base_url': base_url, 'api_key_env': api_key_env,\n"
        "         'timeout_seconds': timeout_seconds, 'auth': auth})\n"
        "    if provider not in PROVIDERS:\n"
        "        raise ValueError('unknown provider')\n"
        "    path = Path(config_path)\n"
        "    path.parent.mkdir(parents=True, exist_ok=True)\n"
        "    lines = ['[llm]', 'provider = ' + json.dumps(provider)]\n"
        "    if model is not None:\n"
        "        lines.append('model = ' + json.dumps(model))\n"
        "    for key, value in (('base_url', base_url), ('api_key_env', api_key_env),\n"
        "                       ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
        "        if value is not None:\n"
        "            lines.append(key + ' = ' + json.dumps(value))\n"
        "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
        "\n"
        "\n"
        "def load_config(config_path=None):\n"
        "    _log('load_config', {'config_path': str(config_path)})\n"
        "    path = Path(config_path) if config_path is not None else Path('hotdocs.toml')\n"
        "    if not path.is_file():\n"
        "        return None\n"
        "    try:\n"
        "        data = tomllib.loads(path.read_bytes().decode('utf-8'))\n"
        "    except Exception as exc:\n"
        "        raise ValueError('invalid hotdocs.toml') from exc\n"
        "    llm = data.get('llm')\n"
        "    if llm is None:\n"
        "        return None\n"
        "    if not isinstance(llm, dict) or 'provider' not in llm:\n"
        "        raise ValueError('invalid [llm] table')\n"
        "    return {\n"
        "        'provider': llm.get('provider'),\n"
        "        'model': llm.get('model'),\n"
        "        'base_url': llm.get('base_url'),\n"
        "        'api_key_env': llm.get('api_key_env'),\n"
        "        'timeout_seconds': llm.get('timeout_seconds'),\n"
        "        'auth': llm.get('auth'),\n"
        "    }\n"
    )


def _make_tool_root(base):
    tool_root = base / "toolroot"
    log_dir = base / "logs"
    log_dir.mkdir(parents=True)
    log_path = log_dir / "llm_endpoint.log"
    ep_dir = tool_root / "gen" / "llm-endpoint"
    ep_dir.mkdir(parents=True)
    (ep_dir / "llm_endpoint.py").write_text(_fake_endpoint_source(log_path), encoding="utf-8")
    slug_dir = tool_root / "examples" / "slugify" / "specs" / "product"
    slug_dir.mkdir(parents=True)
    (slug_dir / "slugs.md").write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")
    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool_root, log_path


def _snapshot(root, skip_pycache=False):
    out = {}
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root)
        if skip_pycache and "__pycache__" in rel.parts:
            continue
        if p.is_dir():
            out[rel.as_posix()] = None
        else:
            out[rel.as_posix()] = p.read_bytes()
    return out


def _env():
    env = dict(os.environ)
    env["OPENAI_API_KEY"] = "placeholder"
    return env


@pytest.fixture
def setup(tmp_path, monkeypatch):
    tool_root, log_path = _make_tool_root(tmp_path)
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(project)
    return tool_root, project


def _invoke(argv, tool_root, project, capsys):
    outputs = []
    prompts = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    def input_fn(prompt=""):
        prompts.append(prompt)
        return ""

    capsys.readouterr()
    code = hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=input_fn,
        output_fn=output_fn,
        env=_env(),
        cwd=project,
    )
    captured = capsys.readouterr()
    text = captured.out + "\n" + captured.err + "\n" + "\n".join(outputs) + "\n" + "\n".join(prompts)
    return code, text


USAGE_ERROR_CASES = [
    ["--bogus"],
    ["--provider"],
    ["a", "b"],
    ["--provider", "nope"],
    ["--provider=openai", "--model"],
    ["--provider", "claude-cli", "--base-url", "http://h"],
    ["--provider", "claude-cli", "--api-key-env", "K"],
    ["--provider", "claude-cli", "--auth", "token"],
    ["--provider", "openai", "--model", "m", "--auth", "login"],
    ["--provider", "openai-compatible", "--base-url", "http://h"],
    ["--provider", "openai-compatible", "--model", "m"],
    ["--provider", "openai", "--api-key-env", "9X"],
]


@pytest.mark.parametrize("argv", USAGE_ERROR_CASES)
def test_usage_errors_return_2_and_write_nothing(setup, capsys, argv):
    tool_root, project = setup
    before_project = _snapshot(project)
    before_tool = _snapshot(tool_root, skip_pycache=True)

    code, text = _invoke(list(argv), tool_root, project, capsys)

    assert code == 2
    assert _snapshot(project) == before_project
    assert _snapshot(tool_root, skip_pycache=True) == before_tool
    if argv == ["--provider", "nope"]:
        for key in PROVIDERS:
            assert key in text, key


def test_api_key_pasted_as_env_name_is_not_echoed(setup, capsys):
    tool_root, project = setup
    before_project = _snapshot(project)
    before_tool = _snapshot(tool_root, skip_pycache=True)

    code, text = _invoke(
        ["--provider", "openai", "--api-key-env", "sk-abc123"], tool_root, project, capsys
    )
    assert code == 2
    assert "sk-abc123" not in text
    assert _snapshot(project) == before_project
    assert _snapshot(tool_root, skip_pycache=True) == before_tool

    code, text = _invoke(
        ["--provider", "openai", "--api-key-env=sk-abc123"], tool_root, project, capsys
    )
    assert code == 2
    assert "sk-abc123" not in text
    assert _snapshot(project) == before_project
    assert _snapshot(tool_root, skip_pycache=True) == before_tool


def _success_variants(d):
    return [
        ["--provider", "openai", "--yes", d],
        ["--yes", "--provider", "openai", d],
        [d, "--provider", "openai", "--yes"],
        ["--provider=openai", "--yes", d],
        ["--yes", d, "--provider=openai"],
        [d, "--yes", "--provider=openai"],
    ]


@pytest.mark.parametrize("index", range(6))
def test_provider_openai_yes_dir_returns_0(tmp_path, monkeypatch, capsys, index):
    tool_root, _log = _make_tool_root(tmp_path)
    cwd = tmp_path / "elsewhere"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    target = tmp_path / "target"
    target.mkdir()
    argv = _success_variants(str(target))[index]

    code, _text = _invoke(argv, tool_root, cwd, capsys)
    assert code == 0


def test_main_signature_and_usage_error(tmp_path, monkeypatch, capsys):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.chdir(empty)
    params = list(inspect.signature(hotdocs_init.main).parameters)
    assert params == ["argv"]
    assert hotdocs_init.main(["--bogus"]) == 2