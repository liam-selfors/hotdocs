# hotdocs-criterion: sha256:7e25be8ace5006d458c7a8384ad201b3a54c2c6d106630323c5d600b8279edda
import importlib.metadata
import json
import os
from pathlib import Path

import hotdocs_init


PROVIDERS_LITERAL = {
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


def _fake_llm_endpoint_source(log_path):
    src = ""
    src += "import json\n"
    src += "import tomllib\n"
    src += "from pathlib import Path\n"
    src += "\n"
    src += "LOG = " + repr(str(log_path)) + "\n"
    src += "PROVIDERS = " + repr(PROVIDERS_LITERAL) + "\n"
    src += "\n"
    src += "def _log(name):\n"
    src += "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    src += "        fh.write(name + '\\n')\n"
    src += "\n"
    src += "def detect_providers(env=None, probe_ollama=True):\n"
    src += "    _log('detect_providers')\n"
    src += "    out = []\n"
    src += "    for name, info in PROVIDERS.items():\n"
    src += "        available = name == 'ollama'\n"
    src += "        out.append({\n"
    src += "            'provider': name,\n"
    src += "            'available': available,\n"
    src += "            'reason': 'running' if available else 'not configured',\n"
    src += "            'suggested_model': info['suggested_model'],\n"
    src += "            'api_key_env': info['default_api_key_env'],\n"
    src += "        })\n"
    src += "    return out\n"
    src += "\n"
    src += "def check_connection(provider, model, base_url=None, api_key_env=None, timeout_seconds=30, auth=None):\n"
    src += "    _log('check_connection')\n"
    src += "    if provider not in PROVIDERS:\n"
    src += "        raise ValueError('unknown provider')\n"
    src += "    if PROVIDERS[provider]['needs_base_url'] and not base_url:\n"
    src += "        raise ValueError('base_url required')\n"
    src += "    return {'ok': True, 'error': None}\n"
    src += "\n"
    src += "def save_config(config_path, provider, model, base_url=None, api_key_env=None, timeout_seconds=None, auth=None):\n"
    src += "    _log('save_config')\n"
    src += "    if provider not in PROVIDERS:\n"
    src += "        raise ValueError('unknown provider')\n"
    src += "    path = Path(config_path)\n"
    src += "    path.parent.mkdir(parents=True, exist_ok=True)\n"
    src += "    lines = ['[llm]', 'provider = ' + json.dumps(provider), 'model = ' + json.dumps(model)]\n"
    src += "    for key, value in (('base_url', base_url), ('api_key_env', api_key_env), ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
    src += "        if value is not None:\n"
    src += "            lines.append(key + ' = ' + json.dumps(value))\n"
    src += "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
    src += "\n"
    src += "def load_config(config_path=None):\n"
    src += "    _log('load_config')\n"
    src += "    path = Path(config_path) if config_path is not None else Path('hotdocs.toml')\n"
    src += "    if not path.is_file():\n"
    src += "        return None\n"
    src += "    try:\n"
    src += "        data = tomllib.loads(path.read_bytes().decode('utf-8'))\n"
    src += "    except Exception as exc:\n"
    src += "        raise ValueError('invalid hotdocs.toml') from exc\n"
    src += "    llm = data.get('llm')\n"
    src += "    if llm is None:\n"
    src += "        return None\n"
    src += "    return {\n"
    src += "        'provider': llm.get('provider'),\n"
    src += "        'model': llm.get('model'),\n"
    src += "        'base_url': llm.get('base_url'),\n"
    src += "        'api_key_env': llm.get('api_key_env'),\n"
    src += "        'timeout_seconds': llm.get('timeout_seconds'),\n"
    src += "        'auth': llm.get('auth'),\n"
    src += "    }\n"
    return src


def _make_tool_root(base):
    tool_root = base / "tool"
    log_path = base / "logs" / "llm_endpoint.log"
    log_path.parent.mkdir(parents=True)
    ep_dir = tool_root / "gen" / "llm-endpoint"
    ep_dir.mkdir(parents=True)
    (ep_dir / "llm_endpoint.py").write_text(
        _fake_llm_endpoint_source(log_path), encoding="utf-8"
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
    return tool_root, log_path


def _env():
    return {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")}


def _run(project, tool_root):
    outputs = []
    prompts = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    def input_fn(prompt=""):
        prompts.append(prompt)
        return ""

    code = hotdocs_init.run(
        [str(project), "--yes"],
        tool_root=tool_root,
        input_fn=input_fn,
        output_fn=output_fn,
        env=_env(),
        cwd=project,
    )
    return code, outputs


def _output_lines(outputs):
    lines = []
    for chunk in outputs:
        lines.extend(line.strip() for line in chunk.splitlines())
    return lines


def test_ac_init_008_allowlist_written_and_decisions_only_gitkeep(tmp_path):
    tool_root, log_path = _make_tool_root(tmp_path)
    project = tmp_path / "project"
    project.mkdir()

    code, outputs = _run(project, tool_root)
    assert code in (0, 3), (code, outputs)

    allowlist = project / ".secret-allowlist.json"
    assert allowlist.is_file()
    expected = (json.dumps({"version": 1, "entries": []}, indent=2) + "\n").encode("utf-8")
    assert allowlist.read_bytes() == expected

    decisions = project / "specs" / "decisions"
    assert decisions.is_dir()
    found = sorted(
        p.relative_to(decisions).as_posix() for p in decisions.rglob("*")
    )
    assert found == [".gitkeep"]


def test_ac_init_008_existing_allowlist_skipped(tmp_path):
    tool_root, log_path = _make_tool_root(tmp_path)
    project = tmp_path / "project"
    project.mkdir()
    original = b'{\n  "version": 1,\n  "entries": [],\n  "note": "kept as is"\n}\n'
    allowlist = project / ".secret-allowlist.json"
    allowlist.write_bytes(original)

    code, outputs = _run(project, tool_root)
    assert code in (0, 3), (code, outputs)

    assert allowlist.read_bytes() == original
    assert ".secret-allowlist.json: skipped (exists)" in _output_lines(outputs), outputs