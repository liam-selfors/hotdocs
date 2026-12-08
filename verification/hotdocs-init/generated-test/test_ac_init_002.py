# hotdocs-criterion: sha256:c55ae87b2b444ac7ddd6c76d40d1484b9525a5d3cfeef1da59c5d31d0b5d4455
"""AC-INIT-002: init writes .hotdocs-tool.json from the tool root's version,
copies nothing of the tool, and refuses before writing or loading anything
when the target is the tool root or would shadow a tool component."""

import importlib.metadata
import json
import os
from pathlib import Path

import hotdocs_init


FAKE_LLM_ENDPOINT_BODY = '''
import json
import tomllib
from pathlib import Path


def _log(name):
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(name + "\\n")


_log("import")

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
    _log("detect_providers")
    out = []
    for name, info in PROVIDERS.items():
        available = name == "ollama"
        out.append({
            "provider": name,
            "available": available,
            "reason": "fake: available" if available else "fake: not available",
            "suggested_model": info["suggested_model"],
            "api_key_env": info["default_api_key_env"],
        })
    return out


def check_connection(provider, model, base_url=None, api_key_env=None,
                     timeout_seconds=30, auth=None):
    _log("check_connection")
    if provider not in PROVIDERS:
        raise ValueError("unknown provider: " + str(provider))
    if PROVIDERS[provider]["needs_base_url"] and not base_url:
        raise ValueError("base_url required")
    return {"ok": True, "error": None}


def save_config(config_path, provider, model, base_url=None,
                api_key_env=None, timeout_seconds=None, auth=None):
    _log("save_config")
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
            if stripped.startswith("["):
                in_llm = stripped == "[llm]"
            if not in_llm:
                kept.append(line)
    lines = ["[llm]"]
    lines.append("provider = " + json.dumps(provider))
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
    _log("load_config")
    path = Path(config_path) if config_path is not None else Path("hotdocs.toml")
    if not path.is_file():
        return None
    try:
        data = tomllib.loads(path.read_bytes().decode("utf-8"))
    except Exception as exc:
        raise ValueError("invalid config: " + str(exc))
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


def make_tool_root(base, log_path, with_pyproject=True):
    root = base / "toolroot"
    llm = root / "gen" / "llm-endpoint"
    llm.mkdir(parents=True)
    (llm / "llm_endpoint.py").write_text(
        "LOG_PATH = " + repr(str(log_path)) + "\n" + FAKE_LLM_ENDPOINT_BODY,
        encoding="utf-8",
    )
    ab = root / "gen" / "a-b"
    ab.mkdir(parents=True)
    (ab / "a_b.py").write_text("VALUE = " + repr("a-b") + "\n", encoding="utf-8")
    slugs = root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nA fake example.\n", encoding="utf-8")
    (root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    if with_pyproject:
        (root / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    return root


def snapshot(root):
    snap = {}
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        st = os.stat(d)
        snap[("dir", str(d.relative_to(root)))] = st.st_mtime_ns
        for name in filenames:
            p = d / name
            st = os.stat(p)
            snap[("file", str(p.relative_to(root)))] = (p.read_bytes(), st.st_mtime_ns)
    return snap


def env_for(tmp_path):
    return {"PATH": os.environ.get("PATH", ""), "HOME": str(tmp_path / "home")}


def invoke(argv, tool_root, cwd, tmp_path, outputs):
    return hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=lambda prompt: "",
        output_fn=lambda *a, **k: outputs.append(" ".join(str(x) for x in a)),
        env=env_for(tmp_path),
        cwd=cwd,
    )


def init_args(target):
    return [str(target), "--provider", "ollama", "--model", "llama3.2",
            "--no-test", "--yes"]


def test_init_writes_version_marker_and_empty_gen(tmp_path):
    log_path = tmp_path / "logs" / "calls.log"
    log_path.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log_path)
    target = tmp_path / "project"
    target.mkdir()

    rc = invoke(init_args(target), tool_root, target, tmp_path, [])
    assert rc in (0, 3)

    gen = target / "gen"
    assert gen.is_dir()
    assert list(gen.iterdir()) == []
    others = [p for p in target.iterdir() if p.name not in ("gen", ".hotdocs-tool.json")]
    assert others, "expected R-INIT-001's other entries beside gen/"
    assert not (target / "pipeline").exists()

    marker = target / ".hotdocs-tool.json"
    assert json.loads(marker.read_text(encoding="utf-8")) == {"tool_version": "9.8.7a1"}


def test_init_without_pyproject_writes_unknown(tmp_path):
    log_path = tmp_path / "logs" / "calls.log"
    log_path.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log_path, with_pyproject=False)
    target = tmp_path / "project"
    target.mkdir()

    rc = invoke(init_args(target), tool_root, target, tmp_path, [])
    assert rc in (0, 3)

    marker = target / ".hotdocs-tool.json"
    assert json.loads(marker.read_text(encoding="utf-8")) == {"tool_version": "unknown"}


def test_second_run_leaves_marker_byte_for_byte(tmp_path):
    log_path = tmp_path / "logs" / "calls.log"
    log_path.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log_path)
    target = tmp_path / "project"
    target.mkdir()

    rc = invoke(init_args(target), tool_root, target, tmp_path, [])
    assert rc in (0, 3)
    marker = target / ".hotdocs-tool.json"
    assert marker.is_file()

    # Push the marker's mtime into the past so any rewrite is detectable.
    past = 1_600_000_000
    os.utime(marker, (past, past))
    before_bytes = marker.read_bytes()
    before_mtime = os.stat(marker).st_mtime_ns

    invoke(init_args(target), tool_root, target, tmp_path, [])

    assert marker.read_bytes() == before_bytes
    assert os.stat(marker).st_mtime_ns == before_mtime


def test_collision_refuses_and_writes_nothing(tmp_path, capsys):
    log_path = tmp_path / "logs" / "calls.log"
    log_path.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log_path)
    target = tmp_path / "project"
    (target / "gen" / "a-b").mkdir(parents=True)
    (target / "gen" / "mine").mkdir(parents=True)

    target_before = snapshot(target)
    tool_before = snapshot(tool_root)
    outputs = []

    rc = invoke(init_args(target), tool_root, target, tmp_path, outputs)
    captured = capsys.readouterr()
    text = captured.err + "\n" + captured.out + "\n" + "\n".join(outputs)

    assert rc == 1
    assert "gen/a-b" in text
    assert "gen/mine" not in text
    assert snapshot(target) == target_before
    assert snapshot(tool_root) == tool_before
    assert not log_path.exists() or log_path.read_text(encoding="utf-8") == ""


def test_target_is_tool_root_refuses_and_writes_nothing(tmp_path, capsys):
    log_path = tmp_path / "logs" / "calls.log"
    log_path.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log_path)

    tool_before = snapshot(tool_root)

    rc = invoke(init_args(tool_root), tool_root, tool_root, tmp_path, [])
    capsys.readouterr()

    assert rc == 1
    assert snapshot(tool_root) == tool_before
    assert not log_path.exists() or log_path.read_text(encoding="utf-8") == ""