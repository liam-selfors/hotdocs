# hotdocs-criterion: sha256:a1741b86bb1822981f1c5cff6b72ba17677273f78db5d9db29091ea9a384ee86
"""AC-INIT-001: init creates the project skeleton, a second run changes
nothing, and existing files are never overwritten (R-INIT-001)."""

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
GITIGNORE_LINES = ["/.hotdocs/", "__pycache__/", "*.pyc", ".venv/", "/dist/"]


def _fake_llm_endpoint_source(log_path):
    lines = [
        "import json",
        "import tomllib",
        "from pathlib import Path",
        "",
        "LOG = " + repr(str(log_path)),
        "",
        "",
        "def _log(name):",
        "    with open(LOG, 'a', encoding='utf-8') as handle:",
        "        handle.write(name + '\\n')",
        "",
        "",
        "PROVIDERS = {",
        "    'claude-cli': {'default_base_url': None, 'default_api_key_env': None,",
        "                   'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},",
        "    'anthropic': {'default_base_url': 'https://api.anthropic.com',",
        "                  'default_api_key_env': 'ANTHROPIC_API_KEY',",
        "                  'needs_base_url': False, 'suggested_model': 'claude-sonnet-5'},",
        "    'openai': {'default_base_url': 'https://api.openai.com/v1',",
        "               'default_api_key_env': 'OPENAI_API_KEY',",
        "               'needs_base_url': False, 'suggested_model': 'gpt-6-astra'},",
        "    'openai-compatible': {'default_base_url': None, 'default_api_key_env': None,",
        "                          'needs_base_url': True, 'suggested_model': ''},",
        "    'gemini': {'default_base_url': 'https://generativelanguage.googleapis.com',",
        "               'default_api_key_env': 'GEMINI_API_KEY',",
        "               'needs_base_url': False, 'suggested_model': 'gemini-4-argon'},",
        "    'ollama': {'default_base_url': 'http://localhost:11434',",
        "               'default_api_key_env': None,",
        "               'needs_base_url': False, 'suggested_model': 'llama3.2'},",
        "}",
        "",
        "",
        "def detect_providers(env=None, probe_ollama=True):",
        "    _log('detect_providers')",
        "    out = []",
        "    for name, info in PROVIDERS.items():",
        "        out.append({",
        "            'provider': name,",
        "            'available': name == 'claude-cli',",
        "            'reason': 'fake detection',",
        "            'suggested_model': info['suggested_model'],",
        "            'api_key_env': info['default_api_key_env'],",
        "        })",
        "    return out",
        "",
        "",
        "def check_connection(provider, model, base_url=None, api_key_env=None,",
        "                     timeout_seconds=30, auth=None):",
        "    _log('check_connection')",
        "    if provider not in PROVIDERS:",
        "        raise ValueError('unknown provider: ' + str(provider))",
        "    if PROVIDERS[provider]['needs_base_url'] and not base_url:",
        "        raise ValueError('base_url required')",
        "    return {'ok': True, 'error': None}",
        "",
        "",
        "def save_config(config_path, provider, model, base_url=None, api_key_env=None,",
        "                timeout_seconds=None, auth=None):",
        "    _log('save_config')",
        "    if provider not in PROVIDERS:",
        "        raise ValueError('unknown provider: ' + str(provider))",
        "    out = ['[llm]', 'provider = ' + json.dumps(provider)]",
        "    if model is not None:",
        "        out.append('model = ' + json.dumps(model))",
        "    for key, value in (('base_url', base_url), ('api_key_env', api_key_env),",
        "                       ('timeout_seconds', timeout_seconds), ('auth', auth)):",
        "        if value is not None:",
        "            out.append(key + ' = ' + json.dumps(value))",
        "    path = Path(config_path)",
        "    path.parent.mkdir(parents=True, exist_ok=True)",
        "    path.write_text('\\n'.join(out) + '\\n', encoding='utf-8')",
        "",
        "",
        "def load_config(config_path=None):",
        "    _log('load_config')",
        "    path = Path(config_path) if config_path is not None else Path('hotdocs.toml')",
        "    if not path.is_file():",
        "        return None",
        "    try:",
        "        data = tomllib.loads(path.read_bytes().decode('utf-8'))",
        "    except Exception as exc:",
        "        raise ValueError(str(exc))",
        "    llm = data.get('llm')",
        "    if llm is None:",
        "        return None",
        "    keys = ('provider', 'model', 'base_url', 'api_key_env', 'timeout_seconds', 'auth')",
        "    return {key: llm.get(key) for key in keys}",
        "",
    ]
    return "\n".join(lines)


def _make_tool_root(tmp_path):
    tool_root = tmp_path / "tool"
    log_path = tmp_path / "endpoint-calls.log"
    endpoint_dir = tool_root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True)
    (endpoint_dir / "llm_endpoint.py").write_text(
        _fake_llm_endpoint_source(log_path), encoding="utf-8"
    )
    slugs = tool_root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nAn example product spec.\n", encoding="utf-8")
    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool_root


def _env(tmp_path):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    return {"PATH": os.environ.get("PATH", ""), "HOME": str(home)}


def _call(argv, tool_root, tmp_path, cwd):
    received = []

    def output_fn(*args, **kwargs):
        received.append(" ".join(str(a) for a in args))

    def input_fn(prompt=""):
        return ""

    code = hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=input_fn,
        output_fn=output_fn,
        env=_env(tmp_path),
        cwd=cwd,
    )
    lines = []
    for chunk in received:
        lines.extend(chunk.splitlines())
    return code, lines


def _snapshot(root):
    snap = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_dir():
            snap[rel] = ("dir",)
        else:
            snap[rel] = ("file", path.read_bytes())
    return snap


def _gitignore_lines(project):
    return (project / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_first_run_creates_everything(tmp_path):
    tool_root = _make_tool_root(tmp_path)
    project = tmp_path / "proj"
    project.mkdir()

    code, lines = _call([str(project), "--yes"], tool_root, tmp_path, tmp_path)
    assert code in (0, 3), lines

    for rel in DIRS:
        assert (project / rel).is_dir(), rel
    for rel in GITKEEPS:
        assert (project / rel).is_file(), rel
        assert (project / rel).read_bytes() == b"", rel
    assert (project / "specs" / "glossary.md").read_text(encoding="utf-8").startswith(
        "# Glossary"
    )
    assert (project / ".secret-allowlist.json").is_file()
    gitignore = _gitignore_lines(project)
    for entry in GITIGNORE_LINES:
        assert gitignore.count(entry) == 1, (entry, gitignore)

    for rel in ALL_PATHS:
        assert rel + ": created" in lines, (rel, lines)


def test_second_run_changes_nothing(tmp_path):
    tool_root = _make_tool_root(tmp_path)
    project = tmp_path / "proj"
    project.mkdir()

    code, _ = _call([str(project), "--yes"], tool_root, tmp_path, tmp_path)
    assert code in (0, 3)

    marker = project / ".hotdocs-tool.json"
    assert marker.is_file()
    marker_bytes = marker.read_bytes()
    marker_mtime = marker.stat().st_mtime_ns
    before = _snapshot(project)

    time.sleep(0.05)
    code, lines = _call([str(project), "--yes"], tool_root, tmp_path, tmp_path)
    assert code in (0, 3), lines

    after = _snapshot(project)
    assert after == before
    assert marker.read_bytes() == marker_bytes
    assert marker.stat().st_mtime_ns == marker_mtime

    for rel in ALL_PATHS:
        assert rel + ": skipped (exists)" in lines, (rel, lines)
        assert rel + ": created" not in lines, (rel, lines)


def test_existing_files_are_kept(tmp_path):
    tool_root = _make_tool_root(tmp_path)
    project = tmp_path / "proj"
    (project / "specs").mkdir(parents=True)
    (project / "specs" / "glossary.md").write_text("mine", encoding="utf-8")
    (project / ".gitignore").write_text("/.hotdocs/\n", encoding="utf-8")

    code, lines = _call([str(project), "--yes"], tool_root, tmp_path, tmp_path)
    assert code in (0, 3), lines

    assert (project / "specs" / "glossary.md").read_text(encoding="utf-8") == "mine"
    gitignore = _gitignore_lines(project)
    assert gitignore.count("/.hotdocs/") == 1, gitignore
    for entry in GITIGNORE_LINES[1:]:
        assert gitignore.count(entry) == 1, (entry, gitignore)