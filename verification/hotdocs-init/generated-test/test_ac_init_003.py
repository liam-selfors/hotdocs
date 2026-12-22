# hotdocs-criterion: sha256:4e85666bce0c587ce40cd6c7f8b59c0a6818ef87e3dd37eb87c3a7de3e8814ea
import importlib.metadata
import json
import os
import stat
import subprocess
import tomllib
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
        fh.write(json.dumps({"call": name, "args": payload}, default=str) + "\\n")


def detect_providers(env=None, probe_ollama=True):
    _log("detect_providers", {"probe_ollama": probe_ollama, "env_given": env is not None})
    out = []
    for name, info in PROVIDERS.items():
        out.append({
            "provider": name,
            "available": True,
            "reason": "fake",
            "suggested_model": info["suggested_model"],
            "api_key_env": info["default_api_key_env"],
        })
    return out


def check_connection(provider, model, base_url=None, api_key_env=None, timeout_seconds=30, auth=None):
    _log("check_connection", {"provider": provider, "model": model})
    if provider not in PROVIDERS:
        raise ValueError("unknown provider: " + str(provider))
    if PROVIDERS[provider]["needs_base_url"] and not base_url:
        raise ValueError("base_url required")
    return {"ok": True, "error": None}


def save_config(config_path, provider, model, base_url=None, api_key_env=None, timeout_seconds=None, auth=None):
    _log("save_config", {"config_path": str(config_path), "provider": provider, "model": model})
    if provider not in PROVIDERS:
        raise ValueError("unknown provider: " + str(provider))
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = []
    if path.is_file():
        in_llm = False
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("["):
                in_llm = stripped == "[llm]"
                if in_llm:
                    continue
            if not in_llm:
                kept.append(line)
    lines = ["[llm]", "provider = " + json.dumps(provider)]
    if model is not None:
        lines.append("model = " + json.dumps(model))
    for key, value in (("base_url", base_url), ("api_key_env", api_key_env),
                       ("timeout_seconds", timeout_seconds), ("auth", auth)):
        if value is not None:
            lines.append(key + " = " + json.dumps(value))
    text = "\\n".join(lines) + "\\n"
    rest = "\\n".join(kept).strip()
    if rest:
        text = text + "\\n" + rest + "\\n"
    path.write_text(text, encoding="utf-8")


def load_config(config_path=None):
    _log("load_config", {"config_path": str(config_path)})
    path = Path(config_path) if config_path is not None else Path("hotdocs.toml")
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


def make_tool_root(base, log_path, requirements_lines):
    tool_root = base / "tool"
    ep = tool_root / "gen" / "llm-endpoint"
    ep.mkdir(parents=True)
    (ep / "llm_endpoint.py").write_text(
        "LOG_PATH = " + repr(str(log_path)) + "\n" + FAKE_LLM_ENDPOINT_BODY,
        encoding="utf-8",
    )
    ex = tool_root / "examples" / "slugify" / "specs" / "product"
    ex.mkdir(parents=True)
    (ex / "slugs.md").write_text("# Slugs\n\nA slug example.\n", encoding="utf-8")
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    (tool_root / "requirements.txt").write_text(
        "\n".join(requirements_lines) + "\n", encoding="utf-8"
    )
    return tool_root


def installed_requirements():
    return ["pytest==" + importlib.metadata.version("pytest")]


def make_output(lines):
    def out(*args, **kwargs):
        text = " ".join(str(a) for a in args)
        lines.extend(text.split("\n"))
    return out


def no_input(prompt=""):
    return ""


def has_consecutive(lines, first, second):
    for i in range(len(lines) - 1):
        if lines[i] == first and lines[i + 1] == second:
            return True
    return False


def make_empty_bin(base, name):
    d = base / name
    d.mkdir(parents=True)
    return d


def make_project(base, name):
    p = base / name
    p.mkdir(parents=True)
    return p


def test_missing_requirement_reported_returns_3_no_command(tmp_path, monkeypatch, capsys):
    log_path = tmp_path / "logs" / "llm.log"
    log_path.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log_path, ["pytest==9.2.0", "no-such-pkg-xyz==1.0"])
    tool_root_str = str(tool_root)
    project = make_project(tmp_path, "proj")
    bin_dir = make_empty_bin(tmp_path, "emptybin")

    commands = []

    def fake_popen(*args, **kwargs):
        commands.append(("Popen", args))
        raise OSError("no command may be run")

    def fake_system(*args, **kwargs):
        commands.append(("system", args))
        return 1

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    monkeypatch.setattr(os, "system", fake_system)

    lines = []
    rc = hotdocs_init.run(
        [str(project), "--provider", "ollama", "--model", "llama3.2", "--no-test", "--yes"],
        tool_root=tool_root_str,
        input_fn=no_input,
        output_fn=make_output(lines),
        env={"PATH": str(bin_dir)},
        cwd=str(project),
    )

    assert rc == 3
    # The skeleton was created despite the missing prerequisite.
    toml_path = project / "hotdocs.toml"
    assert toml_path.is_file()
    data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    assert data["llm"]["provider"] == "ollama"
    # No example involved.
    assert not (project / "specs" / "product" / "slugs.md").exists()
    assert not (project / "examples").exists()

    assert "missing: no-such-pkg-xyz==1.0" in lines
    fix = "  fix: pip install -r " + tool_root_str + "/requirements.txt"
    assert has_consecutive(lines, "missing: no-such-pkg-xyz==1.0", fix)
    # pytest is installed, so its line is not reported regardless of version.
    assert "missing: pytest==9.2.0" not in lines

    assert commands == []
    err = capsys.readouterr().err
    assert "missing:" not in err


def test_claude_cli_missing_on_path_returns_3(tmp_path):
    log_path = tmp_path / "logs" / "llm.log"
    log_path.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log_path, installed_requirements())
    project = make_project(tmp_path, "proj")
    bin_dir = make_empty_bin(tmp_path, "emptybin")

    lines = []
    rc = hotdocs_init.run(
        [str(project), "--provider", "claude-cli", "--model", "claude-sonnet-5", "--no-test", "--yes"],
        tool_root=str(tool_root),
        input_fn=no_input,
        output_fn=make_output(lines),
        env={"PATH": str(bin_dir)},
        cwd=str(project),
    )

    assert rc == 3
    assert has_consecutive(lines, "missing: claude on PATH", "  fix: install Claude Code and sign in")


def test_claude_cli_present_on_path_returns_0(tmp_path):
    log_path = tmp_path / "logs" / "llm.log"
    log_path.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log_path, installed_requirements())
    project = make_project(tmp_path, "proj")
    bin_dir = make_empty_bin(tmp_path, "claudebin")
    claude = bin_dir / "claude"
    claude.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    lines = []
    rc = hotdocs_init.run(
        [str(project), "--provider", "claude-cli", "--model", "claude-sonnet-5", "--no-test", "--yes"],
        tool_root=str(tool_root),
        input_fn=no_input,
        output_fn=make_output(lines),
        env={"PATH": str(bin_dir)},
        cwd=str(project),
    )

    assert rc == 0
    assert "missing: claude on PATH" not in lines


def test_ollama_without_claude_on_path_returns_0(tmp_path):
    log_path = tmp_path / "logs" / "llm.log"
    log_path.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log_path, installed_requirements())
    project = make_project(tmp_path, "proj")
    bin_dir = make_empty_bin(tmp_path, "emptybin")

    lines = []
    rc = hotdocs_init.run(
        [str(project), "--provider", "ollama", "--model", "llama3.2", "--no-test", "--yes"],
        tool_root=str(tool_root),
        input_fn=no_input,
        output_fn=make_output(lines),
        env={"PATH": str(bin_dir)},
        cwd=str(project),
    )

    assert rc == 0
    assert "missing: claude on PATH" not in lines