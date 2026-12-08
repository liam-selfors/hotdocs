# hotdocs-criterion: sha256:2f0feb14850817430b6338b0e50cb5c268d145459cc4f7a932f02a2e7099e10c
import inspect
import json
import os
import importlib.metadata
from pathlib import Path

import pytest

import hotdocs_init


FAKE_BODY = '''
import json
import tomllib
from pathlib import Path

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


def _log(name, data):
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"call": name, "args": data}, default=str) + "\\n")


def detect_providers(env=None, probe_ollama=True):
    _log("detect_providers", {"env_given": env is not None, "probe_ollama": probe_ollama})
    out = []
    for name, p in PROVIDERS.items():
        out.append({
            "provider": name,
            "available": name == "openai",
            "reason": "fake",
            "suggested_model": p["suggested_model"],
            "api_key_env": p["default_api_key_env"],
        })
    return out


def check_connection(provider, model, base_url=None, api_key_env=None,
                     timeout_seconds=30, auth=None):
    _log("check_connection", {"provider": provider, "model": model,
                              "base_url": base_url, "api_key_env": api_key_env,
                              "timeout_seconds": timeout_seconds, "auth": auth})
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")
    if PROVIDERS[provider]["needs_base_url"] and not base_url:
        raise ValueError("base_url required")
    return {"ok": True, "error": None}


def save_config(config_path, provider, model, base_url=None, api_key_env=None,
                timeout_seconds=None, auth=None):
    _log("save_config", {"config_path": str(config_path), "provider": provider,
                         "model": model, "base_url": base_url,
                         "api_key_env": api_key_env,
                         "timeout_seconds": timeout_seconds, "auth": auth})
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("bad model")
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = []
    if path.is_file():
        in_llm = False
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                in_llm = stripped == "[llm]"
                if in_llm:
                    continue
            if not in_llm:
                kept.append(line)
    lines = ["[llm]",
             "provider = " + json.dumps(provider),
             "model = " + json.dumps(model)]
    for name, value in (("base_url", base_url), ("api_key_env", api_key_env),
                        ("timeout_seconds", timeout_seconds), ("auth", auth)):
        if value is not None:
            lines.append(name + " = " + json.dumps(value))
    text = "\\n".join(lines) + "\\n"
    rest = "\\n".join(kept).strip()
    if rest:
        text = text + "\\n" + rest + "\\n"
    path.write_text(text, encoding="utf-8")


def load_config(config_path=None):
    _log("load_config", {"config_path": str(config_path)})
    path = Path(config_path) if config_path is not None else Path.cwd() / "hotdocs.toml"
    if not path.is_file():
        return None
    try:
        data = tomllib.loads(path.read_bytes().decode("utf-8"))
    except Exception as exc:
        raise ValueError("invalid hotdocs.toml") from exc
    llm = data.get("llm")
    if llm is None:
        return None
    if not isinstance(llm, dict) or llm.get("provider") not in PROVIDERS:
        raise ValueError("invalid [llm]")
    return {
        "provider": llm.get("provider"),
        "model": llm.get("model"),
        "base_url": llm.get("base_url"),
        "api_key_env": llm.get("api_key_env"),
        "timeout_seconds": llm.get("timeout_seconds"),
        "auth": llm.get("auth"),
    }
'''

PROVIDER_KEYS = ["claude-cli", "anthropic", "openai", "openai-compatible", "gemini", "ollama"]


def make_tool_root(base, log_path):
    root = base / "toolroot"
    mod_dir = root / "gen" / "llm-endpoint"
    mod_dir.mkdir(parents=True)
    (mod_dir / "llm_endpoint.py").write_text(
        "LOG_PATH = " + repr(str(log_path)) + "\n" + FAKE_BODY, encoding="utf-8"
    )
    slugs = root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nA fake example.\n", encoding="utf-8")
    (root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (root / "pyproject.toml").write_text(
        "[project]\n" + "name = " + repr("hotdocs").replace("'", '"') + "\n"
        + "version = " + repr("9.8.7a1").replace("'", '"') + "\n",
        encoding="utf-8",
    )
    return root


def snapshot(directory):
    result = {}
    for dirpath, dirnames, filenames in os.walk(directory):
        rel_dir = os.path.relpath(dirpath, directory)
        result[("dir", rel_dir)] = None
        for name in filenames:
            p = Path(dirpath) / name
            result[("file", os.path.relpath(p, directory))] = p.read_bytes()
    return result


def logged_calls(log_path):
    if not log_path.is_file():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.fixture
def setup(tmp_path):
    log_path = tmp_path / "calls.log"
    tool_root = make_tool_root(tmp_path, log_path)
    project = tmp_path / "project"
    project.mkdir()
    return tool_root, project, log_path


def call_run(argv, tool_root, project, env=None):
    outputs = []
    prompts = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    def input_fn(prompt=""):
        prompts.append(str(prompt))
        return ""

    if env is None:
        env = {"PATH": os.environ.get("PATH", ""), "OPENAI_API_KEY": "placeholder-value"}
    code = hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=input_fn,
        output_fn=output_fn,
        env=env,
        cwd=project,
    )
    return code, outputs, prompts


USAGE_CASES = [
    ["--bogus"],
    ["--provider"],
    ["a", "b"],
    ["--provider", "nope"],
    ["--provider=openai", "--model"],
    ["--provider", "claude-cli", "--base-url", "http://h"],
    ["--provider", "claude-cli", "--api-key-env", "K"],
    ["--provider", "claude-cli", "--auth", "token"],
    ["--provider", "openai", "--model", "m", "--auth", "login"],
    ["--provider", "openai-compatible", "--base-url", "http://h"],
    ["--provider", "openai-compatible", "--model", "m"],
]


@pytest.mark.parametrize("argv", USAGE_CASES, ids=[" ".join(a) for a in USAGE_CASES])
def test_usage_errors_return_2_and_write_nothing(setup, argv, capsys):
    tool_root, project, log_path = setup
    before = snapshot(project)
    code, outputs, prompts = call_run(list(argv), tool_root, project)
    assert code == 2
    assert snapshot(project) == before
    assert "save_config" not in logged_calls(log_path)
    assert "check_connection" not in logged_calls(log_path)


def test_unknown_provider_message_lists_provider_keys(setup, capsys):
    tool_root, project, log_path = setup
    before = snapshot(project)
    code, outputs, prompts = call_run(["--provider", "nope"], tool_root, project)
    captured = capsys.readouterr()
    assert code == 2
    assert snapshot(project) == before
    text = captured.err + captured.out + "\n".join(outputs)
    for key in PROVIDER_KEYS:
        assert key in text, key


@pytest.mark.parametrize("value_parts", [("sk-", "abc123"), ("9", "X")])
def test_invalid_api_key_env_is_not_echoed(setup, capsys, value_parts):
    tool_root, project, log_path = setup
    value = value_parts[0] + value_parts[1]
    before = snapshot(project)
    code, outputs, prompts = call_run(
        ["--provider", "openai", "--api-key-env", value], tool_root, project
    )
    captured = capsys.readouterr()
    assert code == 2
    assert snapshot(project) == before
    assert "save_config" not in logged_calls(log_path)
    secret = "sk-" + "abc123"
    assert secret not in captured.out
    assert secret not in captured.err
    for line in outputs:
        assert secret not in line
    for line in prompts:
        assert secret not in line


def _dir_argvs(project):
    d = str(project)
    return [
        ["--provider", "openai", "--yes", d],
        ["--provider=openai", "--yes", d],
        [d, "--yes", "--provider", "openai"],
        [d, "--yes", "--provider=openai"],
        ["--yes", d, "--provider", "openai"],
        ["--yes", "--provider=openai", d],
    ]


@pytest.mark.parametrize("index", range(6))
def test_provider_yes_dir_returns_0(tmp_path, index):
    log_path = tmp_path / "calls.log"
    tool_root = make_tool_root(tmp_path, log_path)
    project = tmp_path / "project"
    project.mkdir()
    cwd = tmp_path / "elsewhere"
    cwd.mkdir()
    argv = _dir_argvs(project)[index]
    outputs = []

    def output_fn(*args, **kwargs):
        outputs.append(" ".join(str(a) for a in args))

    def input_fn(prompt=""):
        return ""

    env = {"PATH": os.environ.get("PATH", ""), "OPENAI_API_KEY": "placeholder-value"}
    code = hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=input_fn,
        output_fn=output_fn,
        env=env,
        cwd=cwd,
    )
    assert code == 0, outputs


def test_main_signature_and_usage_error(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    params = list(inspect.signature(hotdocs_init.main).parameters)
    assert params == ["argv"]
    assert hotdocs_init.main(["--bogus"]) == 2