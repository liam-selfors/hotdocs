# hotdocs-criterion: sha256:14500798be9385351c464d43c294275cec73dddc802b54355150116a635ce60a
import importlib.metadata
import json
import os
import tomllib
from pathlib import Path

import hotdocs_init


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_ENDPOINT_BODY = '''
import json
from pathlib import Path


def _log(name, **kwargs):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"call": name, "args": kwargs}, default=str) + "\\n")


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
    _log("detect_providers", probe_ollama=probe_ollama)
    out = []
    for name, p in PROVIDERS.items():
        out.append({
            "provider": name,
            "available": name == "ollama",
            "reason": "fake",
            "suggested_model": p["suggested_model"],
            "api_key_env": p["default_api_key_env"],
        })
    return out


def check_connection(provider, model, base_url=None, api_key_env=None,
                     timeout_seconds=30, auth=None):
    _log("check_connection", provider=provider, model=model)
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")
    if PROVIDERS[provider]["needs_base_url"] and not base_url:
        raise ValueError("base_url required")
    return {"ok": True, "error": None}


def save_config(config_path, provider, model, base_url=None, api_key_env=None,
                timeout_seconds=None, auth=None):
    _log("save_config", config_path=str(config_path), provider=provider, model=model)
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")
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
    lines = ["[llm]", "provider = " + json.dumps(provider)]
    if model is not None:
        lines.append("model = " + json.dumps(model))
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
    import tomllib
    _log("load_config", config_path=str(config_path))
    path = Path(config_path) if config_path is not None else Path("hotdocs.toml")
    if not path.exists():
        return None
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(str(exc))
    llm = data.get("llm")
    if llm is None:
        return None
    return {k: llm.get(k) for k in
            ("provider", "model", "base_url", "api_key_env", "timeout_seconds", "auth")}
'''

EXAMPLE_TEXT = "# Slugs\n\nThe example product spec for slugify.\n"


def make_tool_root(tmp_path, log_path, with_endpoint=True, name="toolroot"):
    holder = tmp_path / "holder"
    holder.mkdir(exist_ok=True)
    real = tmp_path / name
    real.mkdir()
    # tool root as given, with a ".." component, so "exactly as given" is observable
    given = Path(str(holder) + "/../" + name)
    if with_endpoint:
        ep = real / "gen" / "llm-endpoint"
        ep.mkdir(parents=True)
        (ep / "llm_endpoint.py").write_text(
            "LOG = " + repr(str(log_path)) + "\n" + FAKE_ENDPOINT_BODY, encoding="utf-8"
        )
    else:
        (real / "gen").mkdir()
    ex = real / "examples" / "slugify" / "specs" / "product"
    ex.mkdir(parents=True)
    (ex / "slugs.md").write_text(EXAMPLE_TEXT, encoding="utf-8")
    (real / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (real / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )
    (real / "QUICKSTART.md").write_text("# Quickstart\n", encoding="utf-8")
    return given


class Out:
    def __init__(self):
        self.parts = []

    def __call__(self, *args, **kwargs):
        sep = kwargs.get("sep", " ")
        end = kwargs.get("end", "\n")
        self.parts.append(sep.join(str(a) for a in args) + end)

    @property
    def text(self):
        return "".join(self.parts)


def make_input():
    calls = []

    def input_fn(prompt=""):
        calls.append(prompt)
        if len(calls) > 100:
            raise RuntimeError("too many questions")
        return ""

    return input_fn


def make_env(tmp_path):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    return {"PATH": os.environ.get("PATH", ""), "HOME": str(home)}


def do_run(argv, tool_root, tmp_path, out=None):
    out = out if out is not None else Out()
    rc = hotdocs_init.run(
        argv,
        tool_root=tool_root,
        input_fn=make_input(),
        output_fn=out,
        env=make_env(tmp_path),
        cwd=tmp_path,
    )
    return rc, out


def snapshot(root):
    snap = {}
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root).as_posix()
        snap[rel] = "<dir>" if p.is_dir() else p.read_bytes()
    return snap


def last_nonempty_line(text):
    lines = [l for l in text.splitlines() if l.strip()]
    return lines[-1] if lines else ""


def test_example_copies_and_prints_next_steps(tmp_path):
    log = tmp_path / "logs" / "endpoint.log"
    log.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log)
    proj = tmp_path / "proj"
    proj.mkdir()

    rc, out = do_run([str(proj), "--example", "--yes"], tool_root, tmp_path)
    assert rc in (0, 3), out.text

    copied = proj / "specs" / "product" / "slugs.md"
    assert copied.is_file()
    assert copied.read_text(encoding="utf-8") == EXAMPLE_TEXT
    assert not (proj / "examples").exists()

    text = out.text
    quickstart = str(tool_root) + "/QUICKSTART.md"
    assert "hotdocs lint" in text
    tail = text[text.rindex("hotdocs lint"):]
    assert "hotdocs generate comp-slugify" in tail
    assert "hotdocs verify" in tail
    assert quickstart in tail
    last = last_nonempty_line(text)
    assert any(s in last for s in (
        "hotdocs lint", "hotdocs generate comp-slugify", "hotdocs verify", quickstart
    )), last


def test_example_never_overwrites_existing_file(tmp_path):
    log = tmp_path / "logs" / "endpoint.log"
    log.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log)
    proj = tmp_path / "proj"
    target = proj / "specs" / "product" / "slugs.md"
    target.parent.mkdir(parents=True)
    mine = "# My own slugs\n\nDo not touch.\n"
    target.write_text(mine, encoding="utf-8")

    do_run([str(proj), "--example", "--yes"], tool_root, tmp_path)

    assert target.read_text(encoding="utf-8") == mine
    assert not (proj / "examples").exists()


def test_no_example_does_not_mention_comp_slugify(tmp_path):
    log = tmp_path / "logs" / "endpoint.log"
    log.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log)
    proj = tmp_path / "proj"
    proj.mkdir()

    rc, out = do_run([str(proj), "--yes"], tool_root, tmp_path)
    assert rc in (0, 3), out.text
    text = out.text
    assert "hotdocs lint" in text
    assert "hotdocs verify" in text
    assert "comp-slugify" not in text
    assert not (proj / "specs" / "product" / "slugs.md").exists()


def _init_project(tmp_path, tool_root):
    proj = tmp_path / "proj"
    proj.mkdir()
    rc, out = do_run(
        [str(proj), "--provider", "ollama", "--model", "llama3.2", "--no-test", "--yes"],
        tool_root, tmp_path,
    )
    assert rc in (0, 3), out.text
    assert (proj / ".hotdocs-tool.json").is_file()
    assert (proj / "hotdocs.toml").is_file()
    return proj


def test_reconfigure_changes_only_hotdocs_toml(tmp_path):
    log = tmp_path / "logs" / "endpoint.log"
    log.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log)
    proj = _init_project(tmp_path, tool_root)

    before = snapshot(proj)
    rc, out = do_run(
        [str(proj), "--reconfigure", "--provider", "openai", "--model", "m", "--no-test"],
        tool_root, tmp_path,
    )
    assert rc in (0, 3), out.text
    after = snapshot(proj)

    assert set(before) == set(after)
    changed = sorted(k for k in before if before[k] != after[k])
    assert changed == ["hotdocs.toml"]

    data = tomllib.loads((proj / "hotdocs.toml").read_text(encoding="utf-8"))
    assert data["llm"]["provider"] == "openai"
    assert data["llm"]["model"] == "m"

    calls = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert any(c["call"] == "save_config" and c["args"]["provider"] == "openai"
               and c["args"]["model"] == "m" for c in calls)


def test_reconfigure_without_llm_endpoint_returns_1(tmp_path):
    log = tmp_path / "logs" / "endpoint.log"
    log.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log)
    proj = _init_project(tmp_path, tool_root)

    bare_root = make_tool_root(tmp_path, log, with_endpoint=False, name="bareroot")
    assert not (Path(str(bare_root)) / "gen" / "llm-endpoint" / "llm_endpoint.py").exists()

    rc, out = do_run(
        [str(proj), "--reconfigure", "--provider", "openai", "--model", "m", "--no-test"],
        bare_root, tmp_path,
    )
    assert rc == 1


def test_reconfigure_on_uninitialised_directory_returns_1_and_writes_nothing(tmp_path):
    log = tmp_path / "logs" / "endpoint.log"
    log.parent.mkdir()
    tool_root = make_tool_root(tmp_path, log)
    proj = tmp_path / "proj"
    (proj / "specs" / "product").mkdir(parents=True)
    (proj / "specs" / "product" / "thing.md").write_text("# Thing\n", encoding="utf-8")

    before = snapshot(proj)
    rc, out = do_run(
        [str(proj), "--reconfigure", "--provider", "openai", "--model", "m", "--no-test"],
        tool_root, tmp_path,
    )
    assert rc == 1
    assert snapshot(proj) == before
    assert not (proj / "hotdocs.toml").exists()
    assert not (proj / ".hotdocs-tool.json").exists()