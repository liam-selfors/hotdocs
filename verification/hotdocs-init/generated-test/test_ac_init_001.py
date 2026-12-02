# hotdocs-criterion: sha256:9d9e29c4886220abaee5c7a7931dac315241524904cb2dbe879a530b35022c9b
import importlib.metadata
import os
import time
from pathlib import Path

import hotdocs_init


DIRS = [
    "specs/product",
    "specs/components",
    "specs/decisions",
    "gen",
    "verification",
]
GITKEEPS = [
    "specs/product/.gitkeep",
    "specs/components/.gitkeep",
    "specs/decisions/.gitkeep",
    "verification/.gitkeep",
]
FILES = ["specs/glossary.md", ".secret-allowlist.json", ".gitignore"]
ALL_PATHS = DIRS + GITKEEPS + FILES
IGNORE_LINES = ["/.hotdocs/", "__pycache__/", "*.pyc", ".venv/", "/dist/"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _fake_llm_endpoint_source(log_path):
    return (
        "import json\n"
        "import tomllib\n"
        "from pathlib import Path\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _log(name):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(name + '\\n')\n"
        "\n"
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
        "def detect_providers(env=None, probe_ollama=True):\n"
        "    _log('detect_providers')\n"
        "    out = []\n"
        "    for name, info in PROVIDERS.items():\n"
        "        available = name == 'ollama'\n"
        "        out.append({\n"
        "            'provider': name,\n"
        "            'available': available,\n"
        "            'reason': 'reachable' if available else 'not configured',\n"
        "            'suggested_model': info['suggested_model'],\n"
        "            'api_key_env': info['default_api_key_env'],\n"
        "        })\n"
        "    return out\n"
        "\n"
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
        "\n"
        "def save_config(config_path, provider, model, base_url=None, api_key_env=None,\n"
        "                timeout_seconds=None, auth=None):\n"
        "    _log('save_config')\n"
        "    if provider not in PROVIDERS:\n"
        "        raise ValueError('unknown provider')\n"
        "    if not isinstance(model, str) or not model.strip():\n"
        "        raise ValueError('invalid model')\n"
        "    path = Path(config_path)\n"
        "    path.parent.mkdir(parents=True, exist_ok=True)\n"
        "    lines = ['[llm]', 'provider = ' + json.dumps(provider),\n"
        "             'model = ' + json.dumps(model)]\n"
        "    for name, value in (('base_url', base_url), ('api_key_env', api_key_env),\n"
        "                        ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
        "        if value is not None:\n"
        "            lines.append(name + ' = ' + json.dumps(value))\n"
        "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
        "\n"
        "\n"
        "def load_config(config_path=None):\n"
        "    _log('load_config')\n"
        "    path = Path(config_path) if config_path is not None else Path('hotdocs.toml')\n"
        "    if not path.is_file():\n"
        "        return None\n"
        "    try:\n"
        "        data = tomllib.loads(path.read_bytes().decode('utf-8'))\n"
        "    except Exception as exc:\n"
        "        raise ValueError(str(exc))\n"
        "    llm = data.get('llm')\n"
        "    if llm is None:\n"
        "        return None\n"
        "    if not isinstance(llm, dict) or 'provider' not in llm or 'model' not in llm:\n"
        "        raise ValueError('invalid [llm]')\n"
        "    keys = ('provider', 'model', 'base_url', 'api_key_env', 'timeout_seconds', 'auth')\n"
        "    return {k: llm.get(k) for k in keys}\n"
    )


def _make_tool_root(base):
    tool_root = base / "toolroot"
    log_dir = base / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "llm-endpoint.log"

    ep_dir = tool_root / "gen" / "llm-endpoint"
    ep_dir.mkdir(parents=True)
    (ep_dir / "llm_endpoint.py").write_text(
        _fake_llm_endpoint_source(log_path), encoding="utf-8"
    )

    ex = tool_root / "examples" / "slugify" / "specs" / "product"
    ex.mkdir(parents=True)
    (ex / "slugs.md").write_text("# Slugs\n\nA small example product.\n", encoding="utf-8")

    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool_root


def _env(base):
    home = base / "home"
    home.mkdir(exist_ok=True)
    return {"PATH": os.environ.get("PATH", ""), "HOME": str(home)}


def _run(project, tool_root, base):
    lines = []

    def out(*args, **kwargs):
        text = " ".join(str(a) for a in args)
        lines.extend(text.splitlines())

    def inp(prompt=""):
        return ""

    code = hotdocs_init.run(
        [str(project), "--yes"],
        tool_root=tool_root,
        input_fn=inp,
        output_fn=out,
        env=_env(base),
        cwd=base,
    )
    return code, lines


def _snapshot(root):
    snap = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir():
            snap[rel] = ("dir",)
        else:
            snap[rel] = (p.read_bytes(), p.stat().st_mtime_ns)
    return snap


def _gitignore_lines(project):
    return (project / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_first_run_creates_everything(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tool_root = _make_tool_root(tmp_path)
    project = tmp_path / "proj"
    project.mkdir()

    code, lines = _run(project, tool_root, tmp_path)
    assert code in (0, 3), lines

    for d in DIRS:
        assert (project / d).is_dir(), d
    for g in GITKEEPS:
        assert (project / g).is_file(), g
        assert (project / g).read_bytes() == b"", g
    glossary = (project / "specs" / "glossary.md").read_text(encoding="utf-8")
    assert glossary.startswith("# Glossary")
    assert (project / ".secret-allowlist.json").is_file()

    ignore = _gitignore_lines(project)
    for entry in IGNORE_LINES:
        assert ignore.count(entry) == 1, (entry, ignore)

    for path in ALL_PATHS:
        assert path + ": created" in lines, (path, lines)


def test_second_run_changes_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tool_root = _make_tool_root(tmp_path)
    project = tmp_path / "proj"
    project.mkdir()

    _run(project, tool_root, tmp_path)
    assert (project / ".hotdocs-tool.json").is_file()
    before = _snapshot(project)
    tool_marker = (project / ".hotdocs-tool.json")
    marker_bytes = tool_marker.read_bytes()
    marker_mtime = tool_marker.stat().st_mtime_ns

    time.sleep(1.1)
    code, lines = _run(project, tool_root, tmp_path)
    assert code in (0, 3), lines

    after = _snapshot(project)
    assert after == before

    assert tool_marker.read_bytes() == marker_bytes
    assert tool_marker.stat().st_mtime_ns == marker_mtime

    for path in ALL_PATHS:
        assert path + ": skipped (exists)" in lines, (path, lines)
        assert path + ": created" not in lines, (path, lines)

    ignore = _gitignore_lines(project)
    for entry in IGNORE_LINES:
        assert ignore.count(entry) == 1, (entry, ignore)


def test_existing_glossary_and_gitignore_kept(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tool_root = _make_tool_root(tmp_path)
    project = tmp_path / "proj"
    (project / "specs").mkdir(parents=True)
    (project / "specs" / "glossary.md").write_text("mine", encoding="utf-8")
    (project / ".gitignore").write_text("/.hotdocs/\n", encoding="utf-8")

    code, lines = _run(project, tool_root, tmp_path)
    assert code in (0, 3), lines

    assert (project / "specs" / "glossary.md").read_text(encoding="utf-8") == "mine"

    ignore = _gitignore_lines(project)
    assert ignore.count("/.hotdocs/") == 1, ignore
    for entry in IGNORE_LINES[1:]:
        assert ignore.count(entry) == 1, (entry, ignore)