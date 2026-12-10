# hotdocs-criterion: sha256:397327334e9084b4672948b2967cdf5e2e9135ddd832f7000b1a2962e8f8f6df
import importlib.metadata
import json
import os
import tomllib
from pathlib import Path

import pytest

import hotdocs_init


PROVIDERS_SOURCE = (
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
)


def fake_llm_endpoint_source(log_path):
    return (
        "import json\n"
        "import tomllib\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(name, args):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps([name, args], default=str) + '\\n')\n"
        "\n"
        + PROVIDERS_SOURCE +
        "\n"
        "def detect_providers(env=None, probe_ollama=True):\n"
        "    _log('detect_providers', {'probe_ollama': probe_ollama})\n"
        "    out = []\n"
        "    for name, info in PROVIDERS.items():\n"
        "        out.append({'provider': name, 'available': True, 'reason': '',\n"
        "                    'suggested_model': info['suggested_model'],\n"
        "                    'api_key_env': info['default_api_key_env']})\n"
        "    return out\n"
        "\n"
        "def check_connection(provider, model, base_url=None, api_key_env=None,\n"
        "                     timeout_seconds=30, auth=None):\n"
        "    _log('check_connection', {'provider': provider, 'model': model})\n"
        "    if provider not in PROVIDERS:\n"
        "        raise ValueError('unknown provider')\n"
        "    if PROVIDERS[provider]['needs_base_url'] and not base_url:\n"
        "        raise ValueError('base_url required')\n"
        "    return {'ok': True, 'error': None}\n"
        "\n"
        "def save_config(config_path, provider, model, base_url=None,\n"
        "                api_key_env=None, timeout_seconds=None, auth=None):\n"
        "    _log('save_config', {'config_path': str(config_path), 'provider': provider,\n"
        "                         'model': model, 'base_url': base_url,\n"
        "                         'api_key_env': api_key_env,\n"
        "                         'timeout_seconds': timeout_seconds, 'auth': auth})\n"
        "    if provider not in PROVIDERS:\n"
        "        raise ValueError('unknown provider')\n"
        "    path = Path(config_path)\n"
        "    path.parent.mkdir(parents=True, exist_ok=True)\n"
        "    lines = ['[llm]']\n"
        "    lines.append('provider = ' + json.dumps(provider))\n"
        "    lines.append('model = ' + json.dumps(model))\n"
        "    for key, value in (('base_url', base_url), ('api_key_env', api_key_env),\n"
        "                       ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
        "        if value is not None:\n"
        "            lines.append(key + ' = ' + json.dumps(value))\n"
        "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
        "\n"
        "def load_config(config_path=None):\n"
        "    _log('load_config', {'config_path': str(config_path)})\n"
        "    path = Path(config_path) if config_path is not None else Path('hotdocs.toml')\n"
        "    if not path.is_file():\n"
        "        return None\n"
        "    try:\n"
        "        data = tomllib.loads(path.read_text(encoding='utf-8'))\n"
        "    except tomllib.TOMLDecodeError as exc:\n"
        "        raise ValueError(str(exc))\n"
        "    llm = data.get('llm')\n"
        "    if llm is None:\n"
        "        return None\n"
        "    return {'provider': llm.get('provider'), 'model': llm.get('model'),\n"
        "            'base_url': llm.get('base_url'), 'api_key_env': llm.get('api_key_env'),\n"
        "            'timeout_seconds': llm.get('timeout_seconds'), 'auth': llm.get('auth')}\n"
    )


def make_fake_tool_root(tool_root, log_path):
    endpoint_dir = tool_root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True)
    (endpoint_dir / "llm_endpoint.py").write_text(
        fake_llm_endpoint_source(log_path), encoding="utf-8"
    )
    slugify = tool_root / "examples" / "slugify" / "specs" / "product"
    slugify.mkdir(parents=True)
    (slugify / "slugs.md").write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")
    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )


ARGVS = [
    ["--provider", "openai-compatible", "--model", "m", "--base-url",
     "http://localhost:8000/v1", "--api-key-env", "MY_VAR", "--no-test"],
    ["--provider", "claude-cli", "--model", "sonnet", "--auth", "key",
     "--no-test"],
    ["--provider", "openai", "--model", "gpt-6-astra", "--no-test"],
]


def test_ac_init_009_written_hotdocs_toml_validates(tmp_path, asset_runner):
    run = asset_runner("schemas/hotdocs-toml.schema.json")

    tool_root = tmp_path / "tool"
    tool_root.mkdir()
    log_path = tmp_path / "logs" / "llm_endpoint.log"
    log_path.parent.mkdir()
    make_fake_tool_root(tool_root, log_path)

    env = {"PATH": os.environ.get("PATH", ""), "MY_VAR": "placeholder"}
    outputs = []

    for index, argv in enumerate(ARGVS):
        project = tmp_path / ("project" + str(index))
        project.mkdir()

        code = hotdocs_init.run(
            [str(project)] + list(argv),
            tool_root=tool_root,
            input_fn=lambda prompt: "",
            output_fn=lambda *a, **k: outputs.append(" ".join(str(x) for x in a)),
            env=dict(env),
            cwd=project,
        )

        config = project / "hotdocs.toml"
        assert config.is_file(), (
            "init " + repr(argv) + " wrote no hotdocs.toml (exit " + repr(code) + ")"
        )
        data = tomllib.loads(config.read_text(encoding="utf-8"))
        errors = run("validate", [data])
        assert errors == [], (
            "hotdocs.toml from " + repr(argv) + " is invalid: " + repr(errors)
            + " for " + repr(data)
        )

    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    save_calls = [json.loads(line) for line in log_lines if json.loads(line)[0] == "save_config"]
    assert len(save_calls) >= len(ARGVS)