# hotdocs-criterion: sha256:88cfe9c6b09f1a69bef609bf69753adb9bd6d9219ffddaf85fecd39f744af282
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
FILES = [
    "specs/glossary.md",
    ".secret-allowlist.json",
    ".gitignore",
]
ALL_PATHS = DIRS + GITKEEPS + FILES
GITIGNORE_LINES = ["/.hotdocs/", "__pycache__/", "*.pyc", ".venv/", "/dist/"]


FAKE_ENDPOINT_BODY = (
    "import json\n"
    "import tomllib\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def _log(name, **kwargs):\n"
    "    entry = {'call': name, 'args': {k: repr(v) for k, v in kwargs.items()}}\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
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
    "    _log('detect_providers', env_given=env is not None, probe_ollama=probe_ollama)\n"
    "    out = []\n"
    "    for name, p in PROVIDERS.items():\n"
    "        available = name == 'claude-cli'\n"
    "        out.append({\n"
    "            'provider': name,\n"
    "            'available': available,\n"
    "            'reason': 'claude command found' if available else 'not configured',\n"
    "            'suggested_model': p['suggested_model'],\n"
    "            'api_key_env': p['default_api_key_env'],\n"
    "        })\n"
    "    return out\n"
    "\n"
    "\n"
    "def check_connection(provider, model, base_url=None, api_key_env=None,\n"
    "                     timeout_seconds=30, auth=None):\n"
    "    _log('check_connection', provider=provider, model=model, base_url=base_url,\n"
    "         api_key_env=api_key_env, timeout_seconds=timeout_seconds, auth=auth)\n"
    "    if provider not in PROVIDERS:\n"
    "        raise ValueError('unknown provider: ' + str(provider))\n"
    "    if PROVIDERS[provider]['needs_base_url'] and not base_url:\n"
    "        raise ValueError('base_url required')\n"
    "    return {'ok': True, 'error': None}\n"
    "\n"
    "\n"
    "def save_config(config_path, provider, model, base_url=None, api_key_env=None,\n"
    "                timeout_seconds=None, auth=None):\n"
    "    _log('save_config', config_path=str(config_path), provider=provider, model=model,\n"
    "         base_url=base_url, api_key_env=api_key_env,\n"
    "         timeout_seconds=timeout_seconds, auth=auth)\n"
    "    if provider not in PROVIDERS:\n"
    "        raise ValueError('unknown provider: ' + str(provider))\n"
    "    if not isinstance(model, str) or not model.strip():\n"
    "        raise ValueError('invalid model')\n"
    "    lines = ['[llm]', 'provider = ' + json.dumps(provider), 'model = ' + json.dumps(model)]\n"
    "    for key, value in (('base_url', base_url), ('api_key_env', api_key_env),\n"
    "                       ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
    "        if value is not None:\n"
    "            lines.append(key + ' = ' + json.dumps(value))\n"
    "    path = Path(config_path)\n"
    "    path.parent.mkdir(parents=True, exist_ok=True)\n"
    "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
    "\n"
    "\n"
    "def load_config(config_path=None):\n"
    "    _log('load_config', config_path=str(config_path))\n"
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
    "    return {\n"
    "        'provider': llm.get('provider'),\n"
    "        'model': llm.get('model'),\n"
    "        'base_url': llm.get('base_url'),\n"
    "        'api_key_env': llm.get('api_key_env'),\n"
    "        'timeout_seconds': llm.get('timeout_seconds'),\n"
    "        'auth': llm.get('auth'),\n"
    "    }\n"
)


def make_tool_root(tmp_path):
    tool_root = tmp_path / "toolroot"
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log_path = log_dir / "endpoint.log"

    endpoint_dir = tool_root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True)
    source = "LOG_PATH = " + repr(str(log_path)) + "\n" + FAKE_ENDPOINT_BODY
    (endpoint_dir / "llm_endpoint.py").write_text(source, encoding="utf-8")

    slugify = tool_root / "examples" / "slugify" / "specs" / "product"
    slugify.mkdir(parents=True)
    (slugify / "slugs.md").write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")

    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool_root, log_path


def make_env():
    env = {"PATH": os.environ.get("PATH", "")}
    if "HOME" in os.environ:
        env["HOME"] = os.environ["HOME"]
    return env


def run_init(argv, tool_root, cwd):
    lines = []

    def output_fn(*args, **kwargs):
        text = " ".join(str(a) for a in args)
        lines.extend(text.split("\n"))

    def input_fn(prompt=""):
        return ""

    rc = hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=input_fn,
        output_fn=output_fn,
        env=make_env(),
        cwd=cwd,
    )
    return rc, lines


def snapshot(root):
    result = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            st = p.stat()
            result[p.relative_to(root).as_posix()] = (p.read_bytes(), st.st_mtime_ns)
    return result


def gitignore_lines(project):
    return (project / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_init_creates_layout_then_second_run_changes_nothing(tmp_path):
    tool_root, _log = make_tool_root(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    project = work / "proj"
    project.mkdir()
    assert list(project.iterdir()) == []

    rc, lines = run_init([str(project), "--yes"], tool_root, work)
    assert rc in (0, 3), (rc, lines)

    for d in DIRS:
        assert (project / d).is_dir(), d
    for g in GITKEEPS:
        assert (project / g).is_file(), g
        assert (project / g).read_bytes() == b"", g
    glossary = (project / "specs" / "glossary.md").read_text(encoding="utf-8")
    assert glossary.startswith("# Glossary")
    assert (project / ".secret-allowlist.json").is_file()
    ignore = gitignore_lines(project)
    for line in GITIGNORE_LINES:
        assert ignore.count(line) == 1, (line, ignore)

    for path in ALL_PATHS:
        assert path + ": created" in lines, (path, lines)

    assert (project / ".hotdocs-tool.json").is_file()
    before = snapshot(project)

    # Ensure any rewrite would show up in the modification time.
    time.sleep(1.1)

    rc2, lines2 = run_init([str(project), "--yes"], tool_root, work)
    assert rc2 in (0, 3), (rc2, lines2)

    after = snapshot(project)
    assert sorted(after) == sorted(before)
    for name, (data, mtime) in before.items():
        assert after[name][0] == data, name
        assert after[name][1] == mtime, name
    assert after[".hotdocs-tool.json"] == before[".hotdocs-tool.json"]

    for path in ALL_PATHS:
        assert path + ": skipped (exists)" in lines2, (path, lines2)
        assert path + ": created" not in lines2, (path, lines2)


def test_init_keeps_existing_glossary_and_gitignore_lines(tmp_path):
    tool_root, _log = make_tool_root(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    project = work / "proj"
    (project / "specs").mkdir(parents=True)
    (project / "specs" / "glossary.md").write_text("mine", encoding="utf-8")
    (project / ".gitignore").write_text("/.hotdocs/\n", encoding="utf-8")

    rc, lines = run_init([str(project), "--yes"], tool_root, work)
    assert rc in (0, 3), (rc, lines)

    assert (project / "specs" / "glossary.md").read_text(encoding="utf-8") == "mine"

    ignore = gitignore_lines(project)
    assert ignore.count("/.hotdocs/") == 1, ignore
    for line in GITIGNORE_LINES[1:]:
        assert ignore.count(line) == 1, (line, ignore)