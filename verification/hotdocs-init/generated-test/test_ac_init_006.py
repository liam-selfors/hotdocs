# hotdocs-criterion: sha256:87394928f2fc1b3fd55e3271dadac0881b3620d219db426d395a42249916a90f
import importlib.metadata
import json
import os
from pathlib import Path

import hotdocs_init


SLUGS_TEXT = "# Slugs\n\nThe example product spec for slugify.\n"

FAKE_ENDPOINT_BODY = (
    "import json\n"
    "import tomllib\n"
    "from pathlib import Path\n"
    "\n"
    "def _log(name, args, kwargs):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps([name, [str(a) for a in args],\n"
    "                            dict((k, str(v)) for k, v in kwargs.items())]) + '\\n')\n"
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
    "    'ollama': {'default_base_url': 'http://localhost:11434', 'default_api_key_env': None,\n"
    "               'needs_base_url': False, 'suggested_model': 'llama3.2'},\n"
    "}\n"
    "\n"
    "def detect_providers(env=None, probe_ollama=True):\n"
    "    _log('detect_providers', [], {'probe_ollama': probe_ollama})\n"
    "    out = []\n"
    "    for name, info in PROVIDERS.items():\n"
    "        ok = name == 'openai'\n"
    "        out.append({'provider': name, 'available': ok,\n"
    "                    'reason': 'ready' if ok else 'not configured',\n"
    "                    'suggested_model': info['suggested_model'],\n"
    "                    'api_key_env': info['default_api_key_env']})\n"
    "    return out\n"
    "\n"
    "def check_connection(provider, model, base_url=None, api_key_env=None,\n"
    "                     timeout_seconds=30, auth=None):\n"
    "    _log('check_connection', [provider, model], {})\n"
    "    if provider not in PROVIDERS:\n"
    "        raise ValueError('unknown provider')\n"
    "    if PROVIDERS[provider]['needs_base_url'] and not base_url:\n"
    "        raise ValueError('base_url required')\n"
    "    return {'ok': True, 'error': None}\n"
    "\n"
    "def save_config(config_path, provider, model, base_url=None, api_key_env=None,\n"
    "                timeout_seconds=None, auth=None):\n"
    "    kw = {}\n"
    "    for k, v in (('base_url', base_url), ('api_key_env', api_key_env),\n"
    "                 ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
    "        if v is not None:\n"
    "            kw[k] = v\n"
    "    _log('save_config', [config_path, provider, model], kw)\n"
    "    if provider not in PROVIDERS:\n"
    "        raise ValueError('unknown provider')\n"
    "    if not isinstance(model, str) or not model.strip():\n"
    "        raise ValueError('bad model')\n"
    "    p = Path(config_path)\n"
    "    p.parent.mkdir(parents=True, exist_ok=True)\n"
    "    lines = ['[llm]', 'provider = ' + json.dumps(provider), 'model = ' + json.dumps(model)]\n"
    "    for k, v in kw.items():\n"
    "        lines.append(k + ' = ' + json.dumps(v))\n"
    "    p.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
    "\n"
    "def load_config(config_path=None):\n"
    "    _log('load_config', [config_path], {})\n"
    "    p = Path(config_path) if config_path is not None else Path('hotdocs.toml')\n"
    "    if not p.is_file():\n"
    "        return None\n"
    "    data = tomllib.loads(p.read_text(encoding='utf-8'))\n"
    "    llm = data.get('llm')\n"
    "    if llm is None:\n"
    "        return None\n"
    "    return {'provider': llm.get('provider'), 'model': llm.get('model'),\n"
    "            'base_url': llm.get('base_url'), 'api_key_env': llm.get('api_key_env'),\n"
    "            'timeout_seconds': llm.get('timeout_seconds'), 'auth': llm.get('auth')}\n"
)


def make_tool_root(base, log_path, with_endpoint=True):
    root = base
    root.mkdir(parents=True, exist_ok=True)
    (root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    (root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    ex = root / "examples" / "slugify" / "specs" / "product"
    ex.mkdir(parents=True)
    (ex / "slugs.md").write_text(SLUGS_TEXT, encoding="utf-8")
    (root / "gen").mkdir(exist_ok=True)
    if with_endpoint:
        d = root / "gen" / "llm-endpoint"
        d.mkdir(parents=True)
        src = "LOG = " + repr(str(log_path)) + "\n" + FAKE_ENDPOINT_BODY
        (d / "llm_endpoint.py").write_text(src, encoding="utf-8")
    return root


def snapshot(directory):
    out = {}
    for p in sorted(Path(directory).rglob("*")):
        rel = p.relative_to(directory).as_posix()
        out[rel] = p.read_bytes() if p.is_file() else None
    return out


class Out:
    def __init__(self):
        self.lines = []

    def __call__(self, *args, **kwargs):
        sep = kwargs.get("sep", " ")
        text = sep.join(str(a) for a in args)
        self.lines.extend(text.split("\n"))

    def text(self):
        return "\n".join(self.lines)


def call_run(argv, tool_root, cwd):
    out = Out()
    env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")}
    rc = hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=lambda prompt: "",
        output_fn=out,
        env=env,
        cwd=cwd,
    )
    return rc, out


def setup(tmp_path, with_endpoint=True, name="tool"):
    log = tmp_path / "logs" / (name + ".log")
    log.parent.mkdir(parents=True, exist_ok=True)
    tool = make_tool_root(tmp_path / name, log, with_endpoint=with_endpoint)
    return str(tool), log


def test_example_copies_slugs_and_prints_next_steps(tmp_path):
    tool_root, _log = setup(tmp_path)
    proj = tmp_path / "proj"
    proj.mkdir()

    rc, out = call_run([str(proj), "--example", "--yes"], tool_root, str(proj))
    assert rc in (0, 3), out.text()

    slugs = proj / "specs" / "product" / "slugs.md"
    assert slugs.is_file()
    assert slugs.read_text(encoding="utf-8") == SLUGS_TEXT
    assert not (proj / "examples").exists()

    lines = out.lines
    guide = tool_root + "/QUICKSTART.md"
    idx = [i for i, l in enumerate(lines) if "hotdocs lint" in l]
    assert idx, out.text()
    tail = "\n".join(lines[idx[-1]:])
    for needed in ("hotdocs lint", "hotdocs generate comp-slugify", "hotdocs verify", guide):
        assert needed in tail, (needed, out.text())
    nonempty = [l for l in lines if l.strip()]
    last = nonempty[-1]
    assert any(
        s in last
        for s in ("hotdocs lint", "hotdocs generate comp-slugify", "hotdocs verify", guide)
    ), out.text()


def test_example_never_overwrites_existing_file(tmp_path):
    tool_root, _log = setup(tmp_path)
    proj = tmp_path / "proj"
    existing = proj / "specs" / "product" / "slugs.md"
    existing.parent.mkdir(parents=True)
    existing.write_text("my own slugs\n", encoding="utf-8")

    call_run([str(proj), "--example", "--yes"], tool_root, str(proj))

    assert existing.read_text(encoding="utf-8") == "my own slugs\n"
    assert not (proj / "examples").exists()


def test_without_example_no_comp_slugify(tmp_path):
    tool_root, _log = setup(tmp_path)
    proj = tmp_path / "proj"
    proj.mkdir()

    rc, out = call_run([str(proj), "--yes"], tool_root, str(proj))
    assert rc in (0, 3), out.text()
    assert "comp-slugify" not in out.text()
    assert "hotdocs lint" in out.text()
    assert not (proj / "specs" / "product" / "slugs.md").exists()


def _init_project(tmp_path, tool_root):
    proj = tmp_path / "proj"
    proj.mkdir()
    rc, out = call_run([str(proj), "--yes"], tool_root, str(proj))
    assert rc in (0, 3), out.text()
    assert (proj / ".hotdocs-tool.json").is_file()
    assert (proj / "hotdocs.toml").is_file()
    return proj


def test_reconfigure_changes_only_hotdocs_toml(tmp_path):
    tool_root, log = setup(tmp_path)
    proj = _init_project(tmp_path, tool_root)
    before = snapshot(proj)
    if log.exists():
        log.unlink()

    rc, out = call_run(
        [str(proj), "--reconfigure", "--provider", "openai", "--model", "m", "--no-test"],
        tool_root,
        str(proj),
    )
    assert rc == 0, out.text()

    after = snapshot(proj)
    assert set(after) == set(before)
    changed = [k for k in after if after[k] != before[k]]
    assert changed == ["hotdocs.toml"]
    text = (proj / "hotdocs.toml").read_text(encoding="utf-8")
    assert 'provider = "openai"' in text
    assert 'model = "m"' in text

    calls = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
    saves = [c for c in calls if c[0] == "save_config"]
    assert len(saves) == 1
    assert saves[0][1][1:] == ["openai", "m"]
    assert not any(c[0] == "check_connection" for c in calls)


def test_reconfigure_without_endpoint_returns_1(tmp_path):
    tool_root, _log = setup(tmp_path)
    proj = _init_project(tmp_path, tool_root)
    bare_root, _bare_log = setup(tmp_path, with_endpoint=False, name="bare_tool")
    before = snapshot(proj)

    rc, out = call_run(
        [str(proj), "--reconfigure", "--provider", "openai", "--model", "m", "--no-test"],
        bare_root,
        str(proj),
    )
    assert rc == 1
    assert snapshot(proj) == before


def test_reconfigure_uninitialised_returns_1_writes_nothing(tmp_path):
    tool_root, log = setup(tmp_path)
    proj = tmp_path / "proj"
    (proj / "specs").mkdir(parents=True)
    before = snapshot(proj)

    rc, out = call_run(
        [str(proj), "--reconfigure", "--provider", "openai", "--model", "m", "--no-test"],
        tool_root,
        str(proj),
    )
    assert rc == 1
    assert snapshot(proj) == before
    assert not (proj / "hotdocs.toml").exists()
    if log.exists():
        calls = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
        assert not any(c[0] == "save_config" for c in calls)