# hotdocs-criterion: sha256:cb5570897cadc2b03b3d3fceb9058f782360577ff8b9753eb82bd26665c15e57
import importlib.metadata
import json
import os
from pathlib import Path

import hotdocs_init


FAKE_ENDPOINT_BODY = '''
import json as _json
import tomllib as _tomllib
from pathlib import Path as _Path


def _log(line):
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(line + "\\n")


_log("import")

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
    _log("detect_providers")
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
    _log("check_connection " + str(provider) + " " + str(model))
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")
    if PROVIDERS[provider]["needs_base_url"] and not base_url:
        raise ValueError("base_url required")
    return {"ok": True, "error": None}


def save_config(config_path, provider, model, base_url=None, api_key_env=None,
                timeout_seconds=None, auth=None):
    _log("save_config " + str(provider) + " " + str(model))
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")
    path = _Path(config_path)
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
    lines = ["[llm]", "provider = " + _json.dumps(provider)]
    if model is not None:
        lines.append("model = " + _json.dumps(model))
    for name, value in (("base_url", base_url), ("api_key_env", api_key_env),
                        ("timeout_seconds", timeout_seconds), ("auth", auth)):
        if value is not None:
            lines.append(name + " = " + _json.dumps(value))
    text = "\\n".join(lines) + "\\n"
    if kept and any(k.strip() for k in kept):
        text = text + "\\n" + "\\n".join(kept) + "\\n"
    path.write_text(text, encoding="utf-8")


def load_config(config_path=None):
    _log("load_config")
    path = _Path(config_path) if config_path is not None else _Path("hotdocs.toml")
    if not path.exists():
        return None
    try:
        data = _tomllib.loads(path.read_bytes().decode("utf-8"))
    except Exception as exc:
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


def make_tool_root(base, log_path, with_pyproject):
    tool = base / "tool"
    ep = tool / "gen" / "llm-endpoint"
    ep.mkdir(parents=True)
    (ep / "llm_endpoint.py").write_text(
        "LOG_PATH = " + repr(str(log_path)) + "\n" + FAKE_ENDPOINT_BODY,
        encoding="utf-8",
    )
    ab = tool / "gen" / "a-b"
    ab.mkdir(parents=True)
    (ab / "a_b.py").write_text("def hello():\n    return 1\n", encoding="utf-8")
    slugs = tool / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nA fake product spec.\n", encoding="utf-8")
    (tool / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    if with_pyproject:
        (tool / "pyproject.toml").write_text(
            '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
        )
    return tool


def make_env(base):
    home = base / "home"
    home.mkdir(exist_ok=True)
    return {"PATH": os.environ.get("PATH", ""), "HOME": str(home)}


def run_init(target, tool, base, extra=None):
    outputs = []
    argv = [str(target), "--yes", "--no-test", "--provider", "ollama",
            "--model", "llama3.2"]
    if extra:
        argv = argv + extra
    rc = hotdocs_init.run(
        argv,
        tool_root=tool,
        input_fn=lambda prompt: "",
        output_fn=lambda *a, **k: outputs.append(" ".join(str(x) for x in a)),
        env=make_env(base),
        cwd=str(target),
    )
    return rc, "\n".join(outputs)


def snapshot(root):
    root = Path(root)
    result = {}
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        for name in dirnames:
            p = d / name
            st = p.lstat()
            result[str(p.relative_to(root))] = ("d", st.st_mtime_ns)
        for name in filenames:
            p = d / name
            st = p.lstat()
            result[str(p.relative_to(root))] = ("f", p.read_bytes(), st.st_mtime_ns)
    return result


def test_init_writes_tool_marker_and_empty_gen(tmp_path):
    log_path = tmp_path / "logs" / "llm.log"
    log_path.parent.mkdir()
    tool = make_tool_root(tmp_path, log_path, with_pyproject=True)
    target = tmp_path / "project"
    target.mkdir()

    rc, _ = run_init(target, tool, tmp_path)
    assert rc in (0, 3)

    gen = target / "gen"
    assert gen.is_dir()
    assert list(gen.iterdir()) == []
    others = [p for p in target.iterdir() if p.name != "gen"]
    assert (target / ".hotdocs-tool.json").is_file()
    assert len(others) >= 2  # .hotdocs-tool.json plus R-INIT-001's other entries
    assert not (target / "pipeline").exists()

    copied = [p for p in target.rglob("*") if p.name in ("a_b.py", "llm_endpoint.py")]
    assert copied == []

    data = json.loads((target / ".hotdocs-tool.json").read_bytes().decode("utf-8"))
    assert data == {"tool_version": "9.8.7a1"}


def test_init_unknown_version_and_rerun_keeps_marker(tmp_path):
    log_path = tmp_path / "logs" / "llm.log"
    log_path.parent.mkdir()
    tool = make_tool_root(tmp_path, log_path, with_pyproject=False)
    target = tmp_path / "project"
    target.mkdir()

    rc, _ = run_init(target, tool, tmp_path)
    assert rc in (0, 3)
    marker = target / ".hotdocs-tool.json"
    data = json.loads(marker.read_bytes().decode("utf-8"))
    assert data == {"tool_version": "unknown"}

    before_bytes = marker.read_bytes()
    before_mtime = marker.stat().st_mtime_ns

    rc2, _ = run_init(target, tool, tmp_path)
    assert rc2 in (0, 3)
    assert marker.read_bytes() == before_bytes
    assert marker.stat().st_mtime_ns == before_mtime


def test_init_refuses_shadowing_component(tmp_path, capsys):
    log_path = tmp_path / "logs" / "llm.log"
    log_path.parent.mkdir()
    tool = make_tool_root(tmp_path, log_path, with_pyproject=True)
    target = tmp_path / "project"
    (target / "gen" / "a-b").mkdir(parents=True)
    (target / "gen" / "mine").mkdir(parents=True)
    (target / "gen" / "mine" / "mine.py").write_text("X = 1\n", encoding="utf-8")

    target_before = snapshot(target)
    tool_before = snapshot(tool)

    rc, out = run_init(target, tool, tmp_path)
    captured = capsys.readouterr()
    text = captured.err + "\n" + captured.out + "\n" + out

    assert rc == 1
    assert "gen/a-b" in text
    assert "gen/mine" not in text
    assert snapshot(target) == target_before
    assert snapshot(tool) == tool_before
    assert not log_path.exists()


def test_init_refuses_tool_root_itself(tmp_path, capsys):
    log_path = tmp_path / "logs" / "llm.log"
    log_path.parent.mkdir()
    tool = make_tool_root(tmp_path, log_path, with_pyproject=True)

    tool_before = snapshot(tool)

    outputs = []
    rc = hotdocs_init.run(
        [str(tool), "--yes", "--no-test", "--provider", "ollama", "--model", "llama3.2"],
        tool_root=tool,
        input_fn=lambda prompt: "",
        output_fn=lambda *a, **k: outputs.append(" ".join(str(x) for x in a)),
        env=make_env(tmp_path),
        cwd=str(tool),
    )
    capsys.readouterr()

    assert rc == 1
    assert snapshot(tool) == tool_before
    assert not log_path.exists()