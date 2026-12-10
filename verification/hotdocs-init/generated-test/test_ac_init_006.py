# hotdocs-criterion: sha256:44384e0181f1ef9f6323464c8355105f037bca64d5f19f79a4351cf4036be6bf
import importlib.metadata
import tomllib
from pathlib import Path

import hotdocs_init


FAKE_ENDPOINT_BODY = (
    "import json\n"
    "import tomllib\n"
    "from pathlib import Path\n"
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
    "def _log(name, **kwargs):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'args': {k: str(v) for k, v in kwargs.items()}}) + '\\n')\n"
    "\n"
    "\n"
    "def detect_providers(env=None, probe_ollama=True):\n"
    "    _log('detect_providers', probe_ollama=probe_ollama)\n"
    "    out = []\n"
    "    for name, info in PROVIDERS.items():\n"
    "        available = name == 'openai'\n"
    "        out.append({\n"
    "            'provider': name,\n"
    "            'available': available,\n"
    "            'reason': '' if available else 'not configured',\n"
    "            'suggested_model': info['suggested_model'],\n"
    "            'api_key_env': info['default_api_key_env'],\n"
    "        })\n"
    "    return out\n"
    "\n"
    "\n"
    "def check_connection(provider, model, base_url=None, api_key_env=None, timeout_seconds=30, auth=None):\n"
    "    _log('check_connection', provider=provider, model=model)\n"
    "    if provider not in PROVIDERS:\n"
    "        raise ValueError('unknown provider')\n"
    "    if PROVIDERS[provider]['needs_base_url'] and not base_url:\n"
    "        raise ValueError('base_url required')\n"
    "    return {'ok': True, 'error': None}\n"
    "\n"
    "\n"
    "def save_config(config_path, provider, model, base_url=None, api_key_env=None, timeout_seconds=None, auth=None):\n"
    "    _log('save_config', config_path=config_path, provider=provider, model=model)\n"
    "    if provider not in PROVIDERS:\n"
    "        raise ValueError('unknown provider')\n"
    "    if not isinstance(model, str) or not model.strip():\n"
    "        raise ValueError('bad model')\n"
    "    path = Path(config_path)\n"
    "    path.parent.mkdir(parents=True, exist_ok=True)\n"
    "    kept = []\n"
    "    if path.exists():\n"
    "        in_llm = False\n"
    "        for line in path.read_text(encoding='utf-8').splitlines():\n"
    "            stripped = line.strip()\n"
    "            if stripped.startswith('['):\n"
    "                in_llm = stripped == '[llm]'\n"
    "            if not in_llm:\n"
    "                kept.append(line)\n"
    "    lines = ['[llm]', 'provider = ' + json.dumps(provider), 'model = ' + json.dumps(model)]\n"
    "    for key, value in (('base_url', base_url), ('api_key_env', api_key_env), ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
    "        if value is not None:\n"
    "            lines.append(key + ' = ' + json.dumps(value))\n"
    "    text = '\\n'.join(lines) + '\\n'\n"
    "    rest = '\\n'.join(l for l in kept).strip()\n"
    "    if rest:\n"
    "        text = text + '\\n' + rest + '\\n'\n"
    "    path.write_text(text, encoding='utf-8')\n"
    "\n"
    "\n"
    "def load_config(config_path=None):\n"
    "    _log('load_config', config_path=config_path)\n"
    "    path = Path(config_path) if config_path is not None else Path('hotdocs.toml')\n"
    "    if not path.exists():\n"
    "        return None\n"
    "    try:\n"
    "        data = tomllib.loads(path.read_text(encoding='utf-8'))\n"
    "    except Exception as exc:\n"
    "        raise ValueError(str(exc))\n"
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

SLUGS_TEXT = "# Slugs\n\nThe example product spec for slugify.\n"
COMPONENT_TEXT = "---\nid: comp-slugify\ntitle: Slugify\nstatus: draft\nowners: [example]\n---\n\n# Slugify\n"


def make_tool_root(base, log_path, with_endpoint=True):
    tool = base
    tool.mkdir(parents=True, exist_ok=True)
    if with_endpoint:
        ep = tool / "gen" / "llm-endpoint"
        ep.mkdir(parents=True, exist_ok=True)
        source = "LOG_PATH = " + repr(str(log_path)) + "\n" + FAKE_ENDPOINT_BODY
        (ep / "llm_endpoint.py").write_text(source, encoding="utf-8")
    else:
        (tool / "gen").mkdir(parents=True, exist_ok=True)
    ex = tool / "examples" / "slugify" / "specs" / "product"
    ex.mkdir(parents=True, exist_ok=True)
    (ex / "slugs.md").write_text(SLUGS_TEXT, encoding="utf-8")
    comp = tool / "examples" / "slugify" / "specs" / "components" / "slugify"
    comp.mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(COMPONENT_TEXT, encoding="utf-8")
    (tool / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool


def snapshot(root):
    root = Path(root)
    result = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir():
            result[rel] = None
        else:
            result[rel] = p.read_bytes()
    return result


class Harness:
    def __init__(self):
        self.lines = []
        self.prompts = []

    def output(self, *args, **kwargs):
        self.lines.append(" ".join(str(a) for a in args))

    def input(self, prompt):
        self.prompts.append(prompt)
        return ""

    def text(self):
        return "\n".join(self.lines)


def call(argv, tool_root, proj, harness):
    env = {"PATH": "/usr/bin:/bin", "OPENAI_API_KEY": "placeholder"}
    return hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=harness.input,
        output_fn=harness.output,
        env=env,
        cwd=str(proj),
    )


def setup(tmp_path, with_endpoint=True, name="tool"):
    logs = tmp_path / "logs"
    logs.mkdir(exist_ok=True)
    log_path = logs / (name + "-calls.log")
    tool = make_tool_root(tmp_path / name, log_path, with_endpoint=with_endpoint)
    proj = tmp_path / "proj"
    proj.mkdir(exist_ok=True)
    return tool, proj


def test_example_copies_and_next_steps(tmp_path):
    tool, proj = setup(tmp_path)
    tool_root = str(tool)
    tool_before = snapshot(tool)
    h = Harness()
    call([str(proj), "--example", "--yes"], tool_root, proj, h)

    copied = proj / "specs" / "product" / "slugs.md"
    assert copied.is_file()
    assert copied.read_text(encoding="utf-8") == SLUGS_TEXT
    comp = proj / "specs" / "components" / "slugify" / "component.md"
    assert comp.is_file()
    assert comp.read_text(encoding="utf-8") == COMPONENT_TEXT
    assert not (proj / "examples").exists()
    assert snapshot(tool) == tool_before

    text = h.text()
    idx = text.rfind("hotdocs lint")
    assert idx != -1, text
    tail = text[idx:]
    assert "hotdocs generate comp-slugify" in tail, text
    assert "hotdocs verify" in tail, text
    assert tool_root + "/QUICKSTART.md" in tail, text


def test_example_never_overwrites_existing_file(tmp_path):
    tool, proj = setup(tmp_path)
    existing = proj / "specs" / "product" / "slugs.md"
    existing.parent.mkdir(parents=True)
    existing.write_text("mine\n", encoding="utf-8")
    h = Harness()
    call([str(proj), "--example", "--yes"], str(tool), proj, h)
    assert existing.read_text(encoding="utf-8") == "mine\n"
    assert not (proj / "examples").exists()


def test_no_example_does_not_mention_slugify(tmp_path):
    tool, proj = setup(tmp_path)
    h = Harness()
    call([str(proj), "--yes"], str(tool), proj, h)
    text = h.text()
    assert "comp-slugify" not in text, text
    assert not (proj / "specs" / "product" / "slugs.md").exists()


def test_reconfigure_changes_only_hotdocs_toml(tmp_path):
    tool, proj = setup(tmp_path)
    h = Harness()
    call(
        [str(proj), "--provider", "openai", "--model", "first", "--no-test", "--yes"],
        str(tool),
        proj,
        h,
    )
    assert (proj / ".hotdocs-tool.json").is_file()
    assert (proj / "hotdocs.toml").is_file()

    before = snapshot(proj)
    tool_before = snapshot(tool)
    h2 = Harness()
    call(
        [str(proj), "--reconfigure", "--provider", "openai", "--model", "m", "--no-test"],
        str(tool),
        proj,
        h2,
    )
    after = snapshot(proj)
    changed = sorted(
        k for k in set(before) | set(after) if before.get(k, b"<absent>") != after.get(k, b"<absent>")
    )
    assert changed == ["hotdocs.toml"], changed
    data = tomllib.loads((proj / "hotdocs.toml").read_text(encoding="utf-8"))
    assert data["llm"]["provider"] == "openai"
    assert data["llm"]["model"] == "m"
    assert snapshot(tool) == tool_before

    bare_tool, _ = setup(tmp_path, with_endpoint=False, name="bare-tool")
    assert not (bare_tool / "gen" / "llm-endpoint" / "llm_endpoint.py").exists()
    assert not (bare_tool / "gen" / "llm-endpoint" / "llm_endpoint" / "__init__.py").exists()
    h3 = Harness()
    code = call(
        [str(proj), "--reconfigure", "--provider", "openai", "--model", "m", "--no-test"],
        str(bare_tool),
        proj,
        h3,
    )
    assert code == 1


def test_reconfigure_uninitialised_directory_refuses(tmp_path):
    tool, proj = setup(tmp_path)
    spec_file = proj / "specs" / "product" / "thing.md"
    spec_file.parent.mkdir(parents=True)
    spec_file.write_text("# Thing\n", encoding="utf-8")
    before = snapshot(proj)
    tool_before = snapshot(tool)
    h = Harness()
    code = call(
        [str(proj), "--reconfigure", "--provider", "openai", "--model", "m", "--no-test"],
        str(tool),
        proj,
        h,
    )
    assert code == 1
    assert snapshot(proj) == before
    assert snapshot(tool) == tool_before