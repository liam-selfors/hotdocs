# hotdocs-criterion: sha256:abd21d974be2d208c2a9ea83d093201b9b3ead215eaba89454c45aaf9745dbbb
import importlib.metadata
import json
import os
import stat
from pathlib import Path

import hotdocs_init


PROVIDER_NOT_CONFIGURED = "provider not configured: gen/llm-endpoint is missing"


def base_providers():
    return {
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
            "suggested_model": "gpt-x",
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


OLLAMA_OPENAI_LISTING = [
    {
        "provider": "ollama",
        "available": False,
        "reason": "not running",
        "suggested_model": "llama3.2",
        "api_key_env": None,
    },
    {
        "provider": "openai",
        "available": True,
        "reason": "key set",
        "suggested_model": "gpt-x",
        "api_key_env": "OPENAI_API_KEY",
    },
]


FAKE_BODY = (
    "_UNSET = object()\n"
    "\n"
    "\n"
    "def _log(entry):\n"
    "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "\n"
    "def detect_providers(env=None, probe_ollama=True):\n"
    "    _log({'fn': 'detect_providers'})\n"
    "    return [dict(e) for e in _LISTING]\n"
    "\n"
    "\n"
    "def check_connection(provider, model, base_url=None, api_key_env=None,\n"
    "                     timeout_seconds=30, auth=None):\n"
    "    _log({'fn': 'check_connection', 'provider': provider, 'model': model})\n"
    "    if provider not in PROVIDERS:\n"
    "        raise ValueError('unknown provider')\n"
    "    if PROVIDERS[provider]['needs_base_url'] and not base_url:\n"
    "        raise ValueError('base_url required')\n"
    "    return {'ok': True, 'error': None}\n"
    "\n"
    "\n"
    "def save_config(config_path, provider, model, base_url=_UNSET,\n"
    "                api_key_env=_UNSET, timeout_seconds=_UNSET, auth=_UNSET):\n"
    "    given = {}\n"
    "    for name, value in (('base_url', base_url), ('api_key_env', api_key_env),\n"
    "                        ('timeout_seconds', timeout_seconds), ('auth', auth)):\n"
    "        if value is not _UNSET:\n"
    "            given[name] = value\n"
    "    _log({'fn': 'save_config', 'config_path': str(config_path),\n"
    "          'provider': provider, 'model': model, 'kwargs': given})\n"
    "    path = Path(config_path)\n"
    "    path.parent.mkdir(parents=True, exist_ok=True)\n"
    "    lines = ['[llm]', 'provider = ' + json.dumps(provider),\n"
    "             'model = ' + json.dumps(model)]\n"
    "    for name, value in given.items():\n"
    "        if value is None:\n"
    "            continue\n"
    "        lines.append(name + ' = ' + json.dumps(value))\n"
    "    path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')\n"
    "\n"
    "\n"
    "def load_config(config_path=None):\n"
    "    _log({'fn': 'load_config'})\n"
    "    if config_path is None:\n"
    "        return None\n"
    "    p = Path(config_path)\n"
    "    if not p.is_file():\n"
    "        return None\n"
    "    try:\n"
    "        data = tomllib.loads(p.read_text(encoding='utf-8'))\n"
    "    except tomllib.TOMLDecodeError as exc:\n"
    "        raise ValueError(str(exc))\n"
    "    llm = data.get('llm')\n"
    "    if not isinstance(llm, dict):\n"
    "        return None\n"
    "    return {k: llm.get(k) for k in ('provider', 'model', 'base_url',\n"
    "                                    'api_key_env', 'timeout_seconds', 'auth')}\n"
)


def make_tool_root(tmp_path, providers, listing, with_endpoint=True):
    root = tmp_path / "tool"
    log = tmp_path / "fake-log.jsonl"
    slugs = root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")
    (root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    gen = root / "gen"
    gen.mkdir()
    if with_endpoint:
        d = gen / "llm-endpoint"
        d.mkdir()
        src = (
            "import json\n"
            "import tomllib\n"
            "from pathlib import Path\n"
            "\n"
            "_LOG = " + repr(str(log)) + "\n"
            "PROVIDERS = " + repr(providers) + "\n"
            "_LISTING = " + repr(listing) + "\n"
            "\n"
            + FAKE_BODY
        )
        (d / "llm_endpoint.py").write_text(src, encoding="utf-8")
    return root, log


def read_log(log):
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def save_calls(log):
    return [e for e in read_log(log) if e["fn"] == "save_config"]


def classify(question):
    q = question.lower()
    if "url" in q:
        return "base_url"
    if "key" in q and ("env" in q or "variable" in q):
        return "api_key_env"
    if "model" in q:
        return "model"
    if "provider" in q:
        return "provider"
    return "other"


class Session:
    def __init__(self, answers):
        self.answers = list(answers)
        self.questions = []
        self.outputs = []

    def input_fn(self, prompt=""):
        self.questions.append(prompt)
        if len(self.questions) > 100:
            raise RuntimeError("too many questions asked")
        if self.answers:
            return self.answers.pop(0)
        return ""

    def output_fn(self, *args, **kwargs):
        self.outputs.append(" ".join(str(a) for a in args))

    def kinds(self):
        return [k for k in (classify(q) for q in self.questions) if k != "other"]

    def text(self):
        return "\n".join(self.outputs)


def empty_env(tmp_path):
    b = tmp_path / "emptybin"
    b.mkdir(exist_ok=True)
    return {"PATH": str(b)}


def project_dir(tmp_path):
    p = tmp_path / "proj"
    p.mkdir()
    return p


def do_run(argv, tool_root, session, env, cwd):
    return hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=session.input_fn,
        output_fn=session.output_fn,
        env=env,
        cwd=cwd,
    )


def test_all_empty_answers_take_defaults(tmp_path):
    tool, log = make_tool_root(tmp_path, base_providers(), OLLAMA_OPENAI_LISTING)
    proj = project_dir(tmp_path)
    s = Session([])
    do_run([str(proj)], tool, s, empty_env(tmp_path), proj)

    assert s.kinds() == ["provider", "model", "api_key_env"], s.questions
    out = s.text()
    assert "ollama" in out
    assert "openai" in out
    calls = save_calls(log)
    assert len(calls) == 1
    c = calls[0]
    assert c["provider"] == "openai"
    assert c["model"] == "gpt-x"
    assert c["kwargs"].get("api_key_env") == "OPENAI_API_KEY"


def test_unrecognised_provider_asked_again_and_number_selects(tmp_path):
    tool, log = make_tool_root(tmp_path, base_providers(), OLLAMA_OPENAI_LISTING)
    proj = project_dir(tmp_path)
    s = Session(["bogus", "2"])
    do_run([str(proj)], tool, s, empty_env(tmp_path), proj)

    assert s.kinds()[:2] == ["provider", "provider"], s.questions
    assert s.kinds() == ["provider", "provider", "model", "api_key_env"], s.questions
    calls = save_calls(log)
    assert len(calls) == 1
    assert calls[0]["provider"] == "openai"
    assert calls[0]["model"] == "gpt-x"


def test_openai_compatible_reasks_model_and_base_url(tmp_path):
    listing = [
        {
            "provider": "openai-compatible",
            "available": True,
            "reason": "configurable",
            "suggested_model": "",
            "api_key_env": None,
        },
    ]
    tool, log = make_tool_root(tmp_path, base_providers(), listing)
    proj = project_dir(tmp_path)
    s = Session(["openai-compatible", "", "m", "", "http://h/v1", ""])
    do_run([str(proj)], tool, s, empty_env(tmp_path), proj)

    kinds = s.kinds()
    assert kinds == [
        "provider", "model", "model", "base_url", "base_url", "api_key_env"
    ], s.questions
    assert kinds.count("model") == 2
    assert kinds.count("base_url") == 2
    calls = save_calls(log)
    assert len(calls) == 1
    c = calls[0]
    assert c["provider"] == "openai-compatible"
    assert c["model"] == "m"
    assert c["kwargs"].get("base_url") == "http://h/v1"
    assert "api_key_env" not in c["kwargs"]


def test_claude_cli_asks_no_base_url_or_key(tmp_path):
    listing = [
        {
            "provider": "claude-cli",
            "available": True,
            "reason": "claude on PATH",
            "suggested_model": "claude-sonnet-5",
            "api_key_env": None,
        },
    ]
    tool, log = make_tool_root(tmp_path, base_providers(), listing)
    proj = project_dir(tmp_path)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    claude = bindir / "claude"
    claude.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    env = {"PATH": str(bindir)}
    s = Session([])
    code = do_run([str(proj)], tool, s, env, proj)

    kinds = s.kinds()
    assert "base_url" not in kinds, s.questions
    assert "api_key_env" not in kinds, s.questions
    assert code == 0


def test_missing_llm_endpoint_reports_and_carries_on(tmp_path):
    tool, log = make_tool_root(tmp_path, base_providers(), OLLAMA_OPENAI_LISTING, with_endpoint=False)
    proj = project_dir(tmp_path)
    s = Session([])
    code = do_run([str(proj), "--yes"], tool, s, empty_env(tmp_path), proj)

    lines = [line.strip() for out in s.outputs for line in out.splitlines()]
    assert PROVIDER_NOT_CONFIGURED in lines, s.outputs
    assert code == 0
    assert not (proj / "hotdocs.toml").exists()


def test_existing_hotdocs_toml_skips_provider_step(tmp_path):
    tool, log = make_tool_root(tmp_path, base_providers(), OLLAMA_OPENAI_LISTING)
    proj = project_dir(tmp_path)
    cfg = proj / "hotdocs.toml"
    original = b'[llm]\nprovider = "openai"\nmodel = "gpt-x"\n'
    cfg.write_bytes(original)
    s = Session([])
    do_run([str(proj)], tool, s, empty_env(tmp_path), proj)

    kinds = s.kinds()
    for k in ("provider", "model", "base_url", "api_key_env"):
        assert k not in kinds, s.questions
    assert "hotdocs.toml" in s.text()
    assert save_calls(log) == []
    assert cfg.read_bytes() == original