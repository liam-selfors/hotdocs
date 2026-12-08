# hotdocs-criterion: sha256:5f6409ddc8895471a75cdea365ab59a98e1daf39da1334921ac22d9f4b3af037
"""AC-INIT-003: init reports missing prerequisites through output_fn and returns 3."""

import importlib.metadata
import os
import stat
import subprocess
from pathlib import Path

import pytest

import hotdocs_init


FAKE_ENDPOINT_BODY = '''
import json
import tomllib
from pathlib import Path


def _log(name, **kw):
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps({"call": name, "args": {k: repr(v) for k, v in kw.items()}}) + "\\n")


PROVIDERS = {
    "claude-cli": {"default_base_url": None, "default_api_key_env": None,
                   "needs_base_url": False, "suggested_model": "claude-sonnet-5"},
    "anthropic": {"default_base_url": "https://api.anthropic.com",
                  "default_api_key_env": "ANTHROPIC_API_KEY",
                  "needs_base_url": False, "suggested_model": "claude-sonnet-5"},
    "openai": {"default_base_url": "https://api.openai.com/v1",
               "default_api_key_env": "OPENAI_API_KEY",
               "needs_base_url": False, "suggested_model": "gpt-6-astra"},
    "openai-compatible": {"default_base_url": None, "default_api_key_env": None,
                          "needs_base_url": True, "suggested_model": ""},
    "gemini": {"default_base_url": "https://generativelanguage.googleapis.com",
               "default_api_key_env": "GEMINI_API_KEY",
               "needs_base_url": False, "suggested_model": "gemini-4-argon"},
    "ollama": {"default_base_url": "http://localhost:11434", "default_api_key_env": None,
               "needs_base_url": False, "suggested_model": "llama3.2"},
}


def detect_providers(env=None, probe_ollama=True):
    _log("detect_providers", env=env, probe_ollama=probe_ollama)
    out = []
    for name, info in PROVIDERS.items():
        out.append({
            "provider": name,
            "available": name == "ollama",
            "reason": "fake",
            "suggested_model": info["suggested_model"],
            "api_key_env": info["default_api_key_env"],
        })
    return out


def check_connection(provider, model, base_url=None, api_key_env=None,
                     timeout_seconds=30, auth=None):
    _log("check_connection", provider=provider, model=model, base_url=base_url,
         api_key_env=api_key_env, timeout_seconds=timeout_seconds, auth=auth)
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")
    if PROVIDERS[provider]["needs_base_url"] and not base_url:
        raise ValueError("base_url required")
    return {"ok": True, "error": None}


def save_config(config_path, provider, model, base_url=None, api_key_env=None,
                timeout_seconds=None, auth=None):
    _log("save_config", config_path=str(config_path), provider=provider, model=model,
         base_url=base_url, api_key_env=api_key_env,
         timeout_seconds=timeout_seconds, auth=auth)
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = []
    if path.is_file():
        in_llm = False
        for line in path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s.startswith("[") and s.endswith("]"):
                in_llm = s == "[llm]"
            if not in_llm:
                kept.append(line)
    lines = ["[llm]", "provider = " + json.dumps(provider), "model = " + json.dumps(model)]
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
    _log("load_config", config_path=str(config_path))
    path = Path(config_path) if config_path is not None else Path("hotdocs.toml")
    if not path.is_file():
        return None
    data = tomllib.loads(path.read_text(encoding="utf-8"))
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


def make_tool_root(base, requirements_lines):
    tool_root = base / "toolroot"
    log_dir = base / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "llm_endpoint.log"
    ep_dir = tool_root / "gen" / "llm-endpoint"
    ep_dir.mkdir(parents=True)
    source = "LOG_PATH = " + repr(str(log_path)) + "\n" + FAKE_ENDPOINT_BODY
    (ep_dir / "llm_endpoint.py").write_text(source, encoding="utf-8")
    slug_dir = tool_root / "examples" / "slugify" / "specs" / "product"
    slug_dir.mkdir(parents=True)
    (slug_dir / "slugs.md").write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")
    (tool_root / "requirements.txt").write_text("\n".join(requirements_lines) + "\n", encoding="utf-8")
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    return tool_root


def collect_lines(calls):
    lines = []
    for args in calls:
        text = " ".join(str(a) for a in args)
        lines.extend(text.split("\n"))
    return lines


def make_output():
    calls = []

    def output_fn(*args, **kwargs):
        calls.append(args)

    return calls, output_fn


def no_input(prompt=""):
    raise AssertionError("init asked a question despite --yes: " + repr(prompt))


def has_consecutive(lines, first, second):
    for i in range(len(lines) - 1):
        if lines[i] == first and lines[i + 1] == second:
            return True
    return False


def make_env(base, bin_dir):
    home = base / "home"
    home.mkdir(exist_ok=True)
    return {"PATH": str(bin_dir), "HOME": str(home)}


def test_missing_requirement_reported_returns_3_and_runs_no_command(tmp_path, monkeypatch):
    tool_root = make_tool_root(tmp_path, ["pytest==9.2.0", "no-such-pkg-xyz==1.0"])
    tool_root_str = str(tool_root)
    project = tmp_path / "project"
    project.mkdir()
    bin_dir = tmp_path / "emptybin"
    bin_dir.mkdir()
    env = make_env(tmp_path, bin_dir)

    commands = []

    def fake_popen(*args, **kwargs):
        commands.append(("Popen", args, kwargs))
        raise RuntimeError("init must not run a command")

    def fake_system(cmd):
        commands.append(("system", cmd))
        raise RuntimeError("init must not run a command")

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    monkeypatch.setattr(os, "system", fake_system)

    calls, output_fn = make_output()
    code = hotdocs_init.run(
        [str(project), "--provider", "ollama", "--model", "llama3.2", "--no-test", "--yes"],
        tool_root=tool_root_str,
        input_fn=no_input,
        output_fn=output_fn,
        env=env,
        cwd=str(project),
    )

    lines = collect_lines(calls)
    assert code == 3, lines
    assert "missing: no-such-pkg-xyz==1.0" in lines, lines
    assert "  fix: pip install -r " + tool_root_str + "/requirements.txt" in lines, lines
    assert has_consecutive(
        lines,
        "missing: no-such-pkg-xyz==1.0",
        "  fix: pip install -r " + tool_root_str + "/requirements.txt",
    ), lines
    # pytest is installed, so it is never reported missing
    assert not any(line.startswith("missing: pytest") for line in lines), lines
    assert commands == []

    # the skeleton was created despite the missing prerequisite
    assert (project / "hotdocs.toml").is_file()
    # no example is involved
    assert not any(p.name == "slugs.md" for p in project.rglob("*"))


def _installed_requirements():
    return ["pytest==" + importlib.metadata.version("pytest")]


def _run_init(tool_root, project, env, provider, model):
    project.mkdir()
    calls, output_fn = make_output()
    code = hotdocs_init.run(
        [str(project), "--provider", provider, "--model", model, "--no-test", "--yes"],
        tool_root=str(tool_root),
        input_fn=no_input,
        output_fn=output_fn,
        env=env,
        cwd=str(project),
    )
    return code, collect_lines(calls)


def test_claude_missing_on_path_for_claude_cli(tmp_path):
    tool_root = make_tool_root(tmp_path, _installed_requirements())
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    env = make_env(tmp_path, bin_dir)

    code, lines = _run_init(tool_root, tmp_path / "p_missing", env, "claude-cli", "claude-sonnet-5")
    assert code == 3, lines
    assert has_consecutive(
        lines, "missing: claude on PATH", "  fix: install Claude Code and sign in"
    ), lines


def test_claude_present_on_path_returns_0(tmp_path):
    tool_root = make_tool_root(tmp_path, _installed_requirements())
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    claude = bin_dir / "claude"
    claude.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    env = make_env(tmp_path, bin_dir)

    code, lines = _run_init(tool_root, tmp_path / "p_present", env, "claude-cli", "claude-sonnet-5")
    assert code == 0, lines
    assert "missing: claude on PATH" not in lines, lines


def test_ollama_without_claude_returns_0(tmp_path):
    tool_root = make_tool_root(tmp_path, _installed_requirements())
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    env = make_env(tmp_path, bin_dir)

    code, lines = _run_init(tool_root, tmp_path / "p_ollama", env, "ollama", "llama3.2")
    assert code == 0, lines
    assert "missing: claude on PATH" not in lines, lines