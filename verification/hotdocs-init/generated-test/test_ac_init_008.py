# hotdocs-criterion: sha256:eda67086a483bcd2172deb352e65918dc18fc4d4b248c9295da86c421942bc6a
import importlib.metadata
import json
import os
from pathlib import Path

import hotdocs_init


FAKE_LLM_ENDPOINT_BODY = '''
import json
import tomllib
from pathlib import Path

PROVIDERS = {
    "claude-cli": {"default_base_url": None, "default_api_key_env": None, "needs_base_url": False, "suggested_model": "claude-sonnet-5"},
    "anthropic": {"default_base_url": "https://api.anthropic.com", "default_api_key_env": "ANTHROPIC_API_KEY", "needs_base_url": False, "suggested_model": "claude-sonnet-5"},
    "openai": {"default_base_url": "https://api.openai.com/v1", "default_api_key_env": "OPENAI_API_KEY", "needs_base_url": False, "suggested_model": "gpt-6-astra"},
    "openai-compatible": {"default_base_url": None, "default_api_key_env": None, "needs_base_url": True, "suggested_model": ""},
    "gemini": {"default_base_url": "https://generativelanguage.googleapis.com", "default_api_key_env": "GEMINI_API_KEY", "needs_base_url": False, "suggested_model": "gemini-4-argon"},
    "ollama": {"default_base_url": "http://localhost:11434", "default_api_key_env": None, "needs_base_url": False, "suggested_model": "llama3.2"},
}


def _log(name, payload):
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"call": name, "args": payload}, default=str) + chr(10))


def detect_providers(env=None, probe_ollama=True):
    _log("detect_providers", {"env_given": env is not None, "probe_ollama": probe_ollama})
    out = []
    for name, info in PROVIDERS.items():
        available = name == "claude-cli"
        out.append({
            "provider": name,
            "available": available,
            "reason": "found on PATH" if available else "not configured",
            "suggested_model": info["suggested_model"],
            "api_key_env": info["default_api_key_env"],
        })
    return out


def check_connection(provider, model, base_url=None, api_key_env=None, timeout_seconds=30, auth=None):
    _log("check_connection", {"provider": provider, "model": model, "base_url": base_url,
                              "api_key_env": api_key_env, "timeout_seconds": timeout_seconds, "auth": auth})
    if provider not in PROVIDERS:
        raise ValueError("unknown provider: " + str(provider))
    if PROVIDERS[provider]["needs_base_url"] and not base_url:
        raise ValueError("base_url required")
    return {"ok": True, "error": None}


def save_config(config_path, provider, model, base_url=None, api_key_env=None, timeout_seconds=None, auth=None):
    _log("save_config", {"config_path": str(config_path), "provider": provider, "model": model,
                         "base_url": base_url, "api_key_env": api_key_env,
                         "timeout_seconds": timeout_seconds, "auth": auth})
    if provider not in PROVIDERS:
        raise ValueError("unknown provider: " + str(provider))
    if not isinstance(model, str) or not model.strip():
        raise ValueError("invalid model")
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = []
    if path.is_file():
        in_llm = False
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                in_llm = stripped == "[llm]"
            if not in_llm:
                kept.append(line)
    lines = ["[llm]", "provider = " + json.dumps(provider), "model = " + json.dumps(model)]
    for key, value in (("base_url", base_url), ("api_key_env", api_key_env),
                       ("timeout_seconds", timeout_seconds), ("auth", auth)):
        if value is not None:
            lines.append(key + " = " + json.dumps(value))
    text = ""
    if kept:
        text = chr(10).join(kept).rstrip() + chr(10) + chr(10)
    text = text + chr(10).join(lines) + chr(10)
    with open(path, "wb") as fh:
        fh.write(text.encode("utf-8"))


def load_config(config_path=None):
    _log("load_config", {"config_path": None if config_path is None else str(config_path)})
    path = Path(config_path) if config_path is not None else Path("hotdocs.toml")
    if not path.is_file():
        return None
    try:
        data = tomllib.loads(path.read_bytes().decode("utf-8"))
    except Exception as exc:
        raise ValueError("invalid config") from exc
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


def make_tool_root(tmp_path):
    tool_root = tmp_path / "tool"
    log_dir = tmp_path / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "llm_endpoint_calls.log"

    endpoint_dir = tool_root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True, exist_ok=True)
    source = "LOG_PATH = " + repr(str(log_path)) + "\n" + FAKE_LLM_ENDPOINT_BODY
    (endpoint_dir / "llm_endpoint.py").write_text(source, encoding="utf-8")

    slugs = tool_root / "examples" / "slugify" / "specs" / "product" / "slugs.md"
    slugs.parent.mkdir(parents=True, exist_ok=True)
    slugs.write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")

    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool_root


def run_init(tmp_path, project, tool_root):
    messages = []

    def output_fn(*args, **kwargs):
        messages.append(" ".join(str(a) for a in args))

    def input_fn(prompt=""):
        return ""

    env = {"PATH": os.environ.get("PATH", "")}
    code = hotdocs_init.run(
        [str(project), "--yes"],
        tool_root=tool_root,
        input_fn=input_fn,
        output_fn=output_fn,
        env=env,
        cwd=project,
    )
    lines = []
    for message in messages:
        lines.extend(message.splitlines())
    return code, lines


def test_creates_allowlist_with_exact_bytes_and_decisions_only_gitkeep(tmp_path):
    tool_root = make_tool_root(tmp_path)
    project = tmp_path / "proj"
    project.mkdir()

    code, _lines = run_init(tmp_path, project, tool_root)
    assert code in (0, 3)

    allowlist = project / ".secret-allowlist.json"
    assert allowlist.is_file()
    expected = (json.dumps({"version": 1, "entries": []}, indent=2) + "\n").encode("utf-8")
    assert allowlist.read_bytes() == expected

    decisions = project / "specs" / "decisions"
    assert decisions.is_dir()
    assert sorted(p.name for p in decisions.iterdir()) == [".gitkeep"]


def test_existing_allowlist_is_unchanged_and_reported_skipped(tmp_path):
    tool_root = make_tool_root(tmp_path)
    project = tmp_path / "proj"
    project.mkdir()

    allowlist = project / ".secret-allowlist.json"
    original = b'{"version": 1, "entries": [], "note": "kept by the project"}\n'
    allowlist.write_bytes(original)

    _code, lines = run_init(tmp_path, project, tool_root)

    assert allowlist.read_bytes() == original
    assert ".secret-allowlist.json: skipped (exists)" in [line.strip() for line in lines]