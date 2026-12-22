# hotdocs-criterion: sha256:7c6fb68b27f0c094ae76297e48121ec30880622dda4c2b2add965dce0d63cd0b
"""AC-INIT-008: init writes .secret-allowlist.json exactly, creates nothing
under specs/decisions/ but .gitkeep, and skips an existing allowlist."""

import importlib.metadata
import json
import os
from pathlib import Path

import hotdocs_init


ALLOWLIST_NAME = ".secret-allowlist.json"
EXPECTED_ALLOWLIST = (
    json.dumps({"version": 1, "entries": []}, indent=2) + "\n"
).encode("utf-8")
SKIP_LINE = ".secret-allowlist.json: skipped (exists)"


def _fake_llm_endpoint_source(log_path):
    return (
        "import json\n"
        "import tomllib\n"
        "from pathlib import Path\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(name):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(name + '\\n')\n"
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
        "def detect_providers(env=None, probe_ollama=True):\n"
        "    _log('detect_providers')\n"
        "    out = []\n"
        "    for name, info in PROVIDERS.items():\n"
        "        available = name == 'ollama'\n"
        "        out.append({\n"
        "            'provider': name,\n"
        "            'available': available,\n"
        "            'reason': 'server reachable' if available else 'not configured',\n"
        "            'suggested_model': info['suggested_model'],\n"
        "            'api_key_env': info['default_api_key_env'],\n"
        "        })\n"
        "    return out\n"
        "\n"
        "def check_connection(provider, model, base_url=None, api_key_env=None,\n"
        "                     timeout_seconds=30, auth=None):\n"
        "    _log('check_connection')\n"
        "    if provider not in PROVIDERS:\n"
        "        raise ValueError('unknown provider')\n"
        "    if PROVIDERS[provider]['needs_base_url'] and not base_url:\n"
        "        raise ValueError('base_url required')\n"
        "    return {'ok': True, 'error': None}\n"
        "\n"
        "def save_config(config_path, provider, model, base_url=None, api_key_env=None,\n"
        "                timeout_seconds=None, auth=None):\n"
        "    _log('save_config')\n"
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
        "def load_config(config_path=None):\n"
        "    _log('load_config')\n"
        "    path = Path(config_path) if config_path is not None else Path.cwd() / 'hotdocs.toml'\n"
        "    if not path.is_file():\n"
        "        return None\n"
        "    try:\n"
        "        data = tomllib.loads(path.read_bytes().decode('utf-8'))\n"
        "    except Exception as exc:\n"
        "        raise ValueError('invalid config') from exc\n"
        "    llm = data.get('llm')\n"
        "    if llm is None:\n"
        "        return None\n"
        "    if not isinstance(llm, dict) or 'provider' not in llm:\n"
        "        raise ValueError('invalid [llm]')\n"
        "    return {\n"
        "        'provider': llm.get('provider'),\n"
        "        'model': llm.get('model'),\n"
        "        'base_url': llm.get('base_url'),\n"
        "        'api_key_env': llm.get('api_key_env'),\n"
        "        'timeout_seconds': llm.get('timeout_seconds'),\n"
        "        'auth': llm.get('auth'),\n"
        "    }\n"
    )


def _make_fake_tool_root(base):
    tool_root = base / "tool"
    logs = base / "logs"
    logs.mkdir(parents=True)
    log_path = logs / "llm_endpoint.log"

    endpoint_dir = tool_root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True)
    (endpoint_dir / "llm_endpoint.py").write_text(
        _fake_llm_endpoint_source(log_path), encoding="utf-8"
    )

    slugs = tool_root / "examples" / "slugify" / "specs" / "product" / "slugs.md"
    slugs.parent.mkdir(parents=True)
    slugs.write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")

    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool_root, log_path


def _run_init(project, tool_root):
    outputs = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    def input_fn(prompt=""):
        return ""

    env = {"PATH": os.environ.get("PATH", "")}
    if "HOME" in os.environ:
        env["HOME"] = os.environ["HOME"]

    rc = hotdocs_init.run(
        [str(project), "--yes"],
        tool_root=tool_root,
        input_fn=input_fn,
        output_fn=output_fn,
        env=env,
        cwd=project,
    )
    return rc, outputs


def _received(outputs, line):
    for msg in outputs:
        if msg == line or line in msg.splitlines():
            return True
    return False


def test_ac_init_008_allowlist_bytes_and_decisions_only_gitkeep(tmp_path):
    tool_root, _log = _make_fake_tool_root(tmp_path)
    project = tmp_path / "proj"
    project.mkdir()

    rc, outputs = _run_init(project, tool_root)
    assert rc in (0, 3), (rc, outputs)

    allowlist = project / ALLOWLIST_NAME
    assert allowlist.is_file()
    assert allowlist.read_bytes() == EXPECTED_ALLOWLIST

    decisions = project / "specs" / "decisions"
    assert decisions.is_dir()
    entries = sorted(
        p.relative_to(decisions).as_posix() for p in decisions.rglob("*")
    )
    assert entries == [".gitkeep"]
    assert (decisions / ".gitkeep").is_file()


def test_ac_init_008_existing_allowlist_skipped(tmp_path):
    tool_root, _log = _make_fake_tool_root(tmp_path)
    project = tmp_path / "proj"
    project.mkdir()

    original = (
        json.dumps(
            {"version": 1, "entries": [], "note": "kept by the project"}
        )
        + "\n"
    ).encode("utf-8")
    allowlist = project / ALLOWLIST_NAME
    allowlist.write_bytes(original)

    rc, outputs = _run_init(project, tool_root)
    assert rc in (0, 3), (rc, outputs)

    assert allowlist.read_bytes() == original
    assert _received(outputs, SKIP_LINE), outputs