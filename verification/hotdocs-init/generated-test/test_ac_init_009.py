# hotdocs-criterion: sha256:ec452c0fc5c41ee320c511d119ec5a7c0f9adda60e36a4ab5697858e670b402d
import importlib.metadata
import json
import os
import tomllib
from pathlib import Path

import pytest

import hotdocs_init


FAKE_LLM_ENDPOINT_BODY = '''
import json
import tomllib
from pathlib import Path


def _log(name, args, kwargs):
    def _plain(value):
        if isinstance(value, (str, int, bool, type(None))):
            return value
        return str(value)
    record = {
        "call": name,
        "args": [_plain(a) for a in args],
        "kwargs": {k: _plain(v) for k, v in kwargs.items()},
    }
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\\n")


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


def detect_providers(env=None, probe_ollama=True):
    _log("detect_providers", [], {"env": None if env is None else "given", "probe_ollama": probe_ollama})
    out = []
    for name, info in PROVIDERS.items():
        out.append({
            "provider": name,
            "available": True,
            "reason": "",
            "suggested_model": info["suggested_model"],
            "api_key_env": info["default_api_key_env"],
        })
    return out


def check_connection(provider, model, base_url=None, api_key_env=None,
                     timeout_seconds=30, auth=None):
    _log("check_connection", [provider, model], {
        "base_url": base_url, "api_key_env": api_key_env,
        "timeout_seconds": timeout_seconds, "auth": auth,
    })
    if provider not in PROVIDERS:
        raise ValueError("unknown provider: " + str(provider))
    if PROVIDERS[provider]["needs_base_url"] and not base_url:
        raise ValueError("base_url required for " + str(provider))
    return {"ok": True, "error": None}


def save_config(config_path, provider, model, base_url=None, api_key_env=None,
                timeout_seconds=None, auth=None):
    _log("save_config", [config_path, provider, model], {
        "base_url": base_url, "api_key_env": api_key_env,
        "timeout_seconds": timeout_seconds, "auth": auth,
    })
    if provider not in PROVIDERS:
        raise ValueError("unknown provider: " + str(provider))
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = []
    if path.exists():
        in_llm = False
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("["):
                in_llm = stripped == "[llm]"
            if not in_llm:
                kept.append(line)
    while kept and not kept[0].strip():
        kept.pop(0)
    lines = ["[llm]", "provider = " + json.dumps(provider)]
    if model is not None:
        lines.append("model = " + json.dumps(model))
    for name, value in (
        ("base_url", base_url),
        ("api_key_env", api_key_env),
        ("timeout_seconds", timeout_seconds),
        ("auth", auth),
    ):
        if value is not None:
            lines.append(name + " = " + json.dumps(value))
    text = "\\n".join(lines) + "\\n"
    if kept:
        text += "\\n" + "\\n".join(kept) + "\\n"
    path.write_text(text, encoding="utf-8")


def load_config(config_path=None):
    _log("load_config", [config_path], {})
    path = Path(config_path) if config_path is not None else Path.cwd() / "hotdocs.toml"
    if not path.is_file():
        return None
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(str(exc))
    llm = data.get("llm")
    if llm is None:
        return None
    return {
        "provider": llm.get("provider"),
        "model": llm.get("model"),
        "base_url": llm.get("base_url"),
        "api_key_env": llm.get("api_key_env"),
        "timeout_seconds": llm.get("timeout_seconds"),
        "auth": llm.get("auth"),
    }
'''


def make_tool_root(root, log_path):
    root.mkdir(parents=True, exist_ok=True)
    endpoint_dir = root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True, exist_ok=True)
    source = "LOG_PATH = " + repr(str(log_path)) + "\n" + FAKE_LLM_ENDPOINT_BODY
    (endpoint_dir / "llm_endpoint.py").write_text(source, encoding="utf-8")

    slugs = root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True, exist_ok=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")

    (root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return root


CASES = [
    [
        "--provider", "openai-compatible", "--model", "m", "--base-url",
        "http://localhost:8000/v1", "--api-key-env", "MY_VAR", "--no-test",
    ],
    ["--provider", "claude-cli", "--model", "sonnet", "--auth", "key", "--no-test"],
    ["--provider", "openai", "--model", "gpt-6-astra", "--no-test"],
]


@pytest.mark.parametrize("argv", CASES, ids=["openai-compatible", "claude-cli", "openai"])
def test_ac_init_009(tmp_path, monkeypatch, asset_runner, argv):
    run = asset_runner("schemas/hotdocs-toml.schema.json")

    log_path = tmp_path / "calls.log"
    tool_root = make_tool_root(tmp_path / "tool", log_path)
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(project)

    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(tmp_path / "home"),
        "MY_VAR": "x",
        "OPENAI_API_KEY": "x",
        "ANTHROPIC_API_KEY": "x",
    }
    questions = []
    outputs = []

    def input_fn(prompt=""):
        questions.append(prompt)
        return ""

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    code = hotdocs_init.run(
        list(argv),
        tool_root=tool_root,
        input_fn=input_fn,
        output_fn=output_fn,
        env=env,
        cwd=project,
    )

    config = project / "hotdocs.toml"
    assert config.is_file(), (
        "no hotdocs.toml written; exit " + repr(code)
        + "; questions " + repr(questions) + "; output " + repr(outputs)
    )

    calls = []
    if log_path.is_file():
        calls = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert any(c["call"] == "save_config" for c in calls), (
        "hotdocs.toml was not written through save_config: " + repr(calls)
    )

    data = tomllib.loads(config.read_text(encoding="utf-8"))
    assert run("validate", [data]) == []