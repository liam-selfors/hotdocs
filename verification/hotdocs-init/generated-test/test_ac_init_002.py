# hotdocs-criterion: sha256:3b45c8a80ae5329f116065578eba7791e8dd071c8e926aa187886eef5c14258e
import importlib.metadata
import json
import os
import time
from pathlib import Path

import hotdocs_init


FAKE_ENDPOINT_BODY = '''
import json
import tomllib
from pathlib import Path


def _log(name, **kwargs):
    Path(LOG).parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as handle:
        handle.write(json.dumps({"call": name, "args": kwargs}, default=str) + "\\n")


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
    _log("detect_providers", env_given=env is not None, probe_ollama=probe_ollama)
    result = []
    for name, info in PROVIDERS.items():
        result.append({
            "provider": name,
            "available": name == "ollama",
            "reason": "fake",
            "suggested_model": info["suggested_model"],
            "api_key_env": info["default_api_key_env"],
        })
    return result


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
         base_url=base_url, api_key_env=api_key_env, timeout_seconds=timeout_seconds,
         auth=auth)
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")
    path = Path(config_path)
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
    lines = ["[llm]", "provider = " + json.dumps(provider), "model = " + json.dumps(model)]
    for name, value in (("base_url", base_url), ("api_key_env", api_key_env),
                        ("timeout_seconds", timeout_seconds), ("auth", auth)):
        if value is not None:
            lines.append(name + " = " + json.dumps(value))
    while kept and not kept[0].strip():
        kept.pop(0)
    text = "\\n".join(lines) + "\\n"
    if kept:
        text = text + "\\n" + "\\n".join(kept) + "\\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def load_config(config_path=None):
    _log("load_config", config_path=str(config_path))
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

PYPROJECT = '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n'


def make_tool_root(base, log_path, with_pyproject):
    root = base / "toolroot"
    endpoint = root / "gen" / "llm-endpoint"
    endpoint.mkdir(parents=True)
    source = "LOG = " + repr(str(log_path)) + "\n" + FAKE_ENDPOINT_BODY
    (endpoint / "llm_endpoint.py").write_text(source, encoding="utf-8")
    other = root / "gen" / "a-b"
    other.mkdir(parents=True)
    (other / "a_b.py").write_text("VALUE = 1\n", encoding="utf-8")
    slugs = root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nA fake example product.\n", encoding="utf-8")
    (root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    if with_pyproject:
        (root / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    return root


def flags():
    return ["--provider", "ollama", "--model", "llama3.2", "--yes", "--no-test"]


def invoke(target, tool_root, cwd, messages):
    return hotdocs_init.run(
        [str(target)] + flags(),
        tool_root=tool_root,
        input_fn=lambda prompt: "",
        output_fn=lambda *args, **kwargs: messages.append(" ".join(str(a) for a in args)),
        env={"PATH": os.environ.get("PATH", "")},
        cwd=cwd,
    )


def snapshot(root):
    out = {}
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_symlink():
            out[rel] = ("link", os.readlink(p))
        elif p.is_dir():
            out[rel] = ("dir",)
        else:
            st = p.stat()
            out[rel] = ("file", p.read_bytes(), st.st_mtime_ns)
    return out


def test_init_writes_marker_with_version_and_copies_no_tool(tmp_path):
    log_path = tmp_path / "logs" / "endpoint.log"
    tool_root = make_tool_root(tmp_path, log_path, with_pyproject=True)
    target = tmp_path / "project"
    target.mkdir()
    work = tmp_path / "work"
    work.mkdir()

    messages = []
    invoke(target, tool_root, work, messages)

    gen = target / "gen"
    assert gen.is_dir()
    assert list(gen.iterdir()) == []
    others = [p.name for p in target.iterdir() if p.name not in ("gen", ".hotdocs-tool.json")]
    assert others, "expected R-INIT-001's other entries beside gen"
    assert not (target / "pipeline").exists()
    marker = target / ".hotdocs-tool.json"
    assert json.loads(marker.read_bytes()) == {"tool_version": "9.8.7a1"}


def test_init_without_pyproject_writes_unknown(tmp_path):
    log_path = tmp_path / "logs" / "endpoint.log"
    tool_root = make_tool_root(tmp_path, log_path, with_pyproject=False)
    target = tmp_path / "project"
    target.mkdir()
    work = tmp_path / "work"
    work.mkdir()

    messages = []
    invoke(target, tool_root, work, messages)

    marker = target / ".hotdocs-tool.json"
    assert json.loads(marker.read_bytes()) == {"tool_version": "unknown"}


def test_second_run_leaves_marker_untouched(tmp_path):
    log_path = tmp_path / "logs" / "endpoint.log"
    tool_root = make_tool_root(tmp_path, log_path, with_pyproject=True)
    target = tmp_path / "project"
    target.mkdir()
    work = tmp_path / "work"
    work.mkdir()

    invoke(target, tool_root, work, [])
    marker = target / ".hotdocs-tool.json"
    first_bytes = marker.read_bytes()
    first_mtime = marker.stat().st_mtime_ns

    time.sleep(0.05)
    invoke(target, tool_root, work, [])

    assert marker.read_bytes() == first_bytes
    assert marker.stat().st_mtime_ns == first_mtime


def test_collision_with_tool_component_refuses_and_writes_nothing(tmp_path, capsys):
    log_path = tmp_path / "logs" / "endpoint.log"
    tool_root = make_tool_root(tmp_path, log_path, with_pyproject=True)
    target = tmp_path / "project"
    (target / "gen" / "a-b").mkdir(parents=True)
    (target / "gen" / "mine").mkdir(parents=True)
    work = tmp_path / "work"
    work.mkdir()

    before_target = snapshot(target)
    before_tool = snapshot(tool_root)
    before_work = snapshot(work)

    messages = []
    code = invoke(target, tool_root, work, messages)
    captured = capsys.readouterr()
    text = captured.err + "\n" + captured.out + "\n" + "\n".join(messages)

    assert code == 1
    assert "gen/a-b" in text
    assert "gen/mine" not in text
    assert snapshot(target) == before_target
    assert snapshot(tool_root) == before_tool
    assert snapshot(work) == before_work
    assert not log_path.exists()


def test_target_is_tool_root_refuses_and_writes_nothing(tmp_path, capsys):
    log_path = tmp_path / "logs" / "endpoint.log"
    tool_root = make_tool_root(tmp_path, log_path, with_pyproject=True)
    work = tmp_path / "work"
    work.mkdir()

    before_tool = snapshot(tool_root)
    before_work = snapshot(work)

    messages = []
    code = invoke(tool_root, tool_root, work, messages)
    capsys.readouterr()

    assert code == 1
    assert snapshot(tool_root) == before_tool
    assert snapshot(work) == before_work
    assert not log_path.exists()