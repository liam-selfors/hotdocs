# hotdocs-criterion: sha256:4ccde0878d4d33b46d984cf60f239480c5315d1e085e6bd509bef053f8321260
import importlib.metadata
import json
import os
import tomllib
from pathlib import Path

import pytest

import hotdocs_init


FAKE_LLM_ENDPOINT_BODY = '''
import json
import os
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


def _log(name, args):
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"call": name, "args": args}, default=str) + "\\n")


def detect_providers(env=None, probe_ollama=True):
    _log("detect_providers", {"env_given": env is not None, "probe_ollama": probe_ollama})
    source = env if env is not None else os.environ
    out = []
    for name, info in PROVIDERS.items():
        key = info["default_api_key_env"]
        if name == "openai-compatible":
            available = False
            reason = "needs a base_url"
        elif key is None:
            available = False
            reason = "not probed"
        else:
            available = bool(source.get(key))
            reason = "" if available else key + " is not set"
        out.append({
            "provider": name,
            "available": available,
            "reason": reason,
            "suggested_model": info["suggested_model"],
            "api_key_env": key or "",
        })
    return out


def check_connection(provider, model, base_url=None, api_key_env=None,
                     timeout_seconds=30, auth=None):
    _log("check_connection", {"provider": provider, "model": model,
                              "base_url": base_url, "api_key_env": api_key_env,
                              "timeout_seconds": timeout_seconds, "auth": auth})
    if provider not in PROVIDERS:
        raise ValueError("unknown provider: " + str(provider))
    if PROVIDERS[provider]["needs_base_url"] and not base_url:
        raise ValueError("base_url is required for " + provider)
    return {"ok": True, "error": None}


def save_config(config_path, provider, model, base_url=None,
                api_key_env=None, timeout_seconds=None, auth=None):
    _log("save_config", {"config_path": str(config_path), "provider": provider,
                         "model": model, "base_url": base_url,
                         "api_key_env": api_key_env,
                         "timeout_seconds": timeout_seconds, "auth": auth})
    if provider not in PROVIDERS:
        raise ValueError("unknown provider: " + str(provider))
    if not isinstance(model, str) or not model.strip():
        raise ValueError("model must be a non-empty string")
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["[llm]",
             "provider = " + json.dumps(provider),
             "model = " + json.dumps(model)]
    for name, value in (("base_url", base_url), ("api_key_env", api_key_env),
                        ("timeout_seconds", timeout_seconds), ("auth", auth)):
        if value is not None:
            lines.append(name + " = " + json.dumps(value))
    path.write_text("\\n".join(lines) + "\\n", encoding="utf-8")


def load_config(config_path=None):
    _log("load_config", {"config_path": str(config_path)})
    path = Path(config_path) if config_path is not None else Path("hotdocs.toml")
    if not path.is_file():
        return None
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ValueError("invalid hotdocs.toml") from exc
    llm = data.get("llm")
    if llm is None:
        return None
    if not isinstance(llm, dict) or "provider" not in llm or "model" not in llm:
        raise ValueError("invalid [llm] table")
    return {
        "provider": llm.get("provider"),
        "model": llm.get("model"),
        "base_url": llm.get("base_url"),
        "api_key_env": llm.get("api_key_env"),
        "timeout_seconds": llm.get("timeout_seconds"),
        "auth": llm.get("auth"),
    }
'''


def make_fake_tool_root(tool_root, log_path):
    endpoint_dir = tool_root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True)
    source = "LOG_PATH = " + repr(str(log_path)) + "\n" + FAKE_LLM_ENDPOINT_BODY
    (endpoint_dir / "llm_endpoint.py").write_text(source, encoding="utf-8")

    slugs = tool_root / "examples" / "slugify" / "specs" / "product"
    slugs.mkdir(parents=True)
    (slugs / "slugs.md").write_text("# Slugs\n\nTurn titles into slugs.\n", encoding="utf-8")

    (tool_root / "requirements.txt").write_text(
        "pytest==" + importlib.metadata.version("pytest") + "\n", encoding="utf-8"
    )
    (tool_root / "pyproject.toml").write_text(
        '[project]\nname = "hotdocs"\nversion = "9.8.7a1"\n', encoding="utf-8"
    )


ARGVS = [
    ["--provider", "openai-compatible", "--model", "m", "--base-url",
     "http://localhost:8000/v1", "--api-key-env", "MY_VAR", "--no-test"],
    ["--provider", "claude-cli", "--model", "sonnet", "--auth", "key",
     "--no-test"],
    ["--provider", "openai", "--model", "gpt-6-astra", "--no-test"],
]


def test_ac_init_009_written_hotdocs_toml_validates(tmp_path, asset_runner):
    run = asset_runner("schemas/hotdocs-toml.schema.json")

    log_dir = tmp_path / "log"
    log_dir.mkdir()
    log_path = log_dir / "calls.log"

    tool_root = tmp_path / "tool"
    make_fake_tool_root(tool_root, log_path)

    projects = tmp_path / "projects"
    projects.mkdir()

    for index, extra in enumerate(ARGVS):
        project = projects / ("p" + str(index))
        project.mkdir()

        questions = []

        def input_fn(prompt, _questions=questions):
            _questions.append(prompt)
            return ""

        outputs = []

        def output_fn(*args, _outputs=outputs, **kwargs):
            _outputs.append(" ".join(str(a) for a in args))

        env = {"PATH": os.environ.get("PATH", "")}
        if index == 0:
            env["MY_VAR"] = "placeholder"

        if log_path.exists():
            log_path.unlink()

        code = hotdocs_init.run(
            [str(project)] + list(extra),
            tool_root=tool_root,
            input_fn=input_fn,
            output_fn=output_fn,
            env=env,
            cwd=projects,
        )

        assert code in (0, 3), (extra, code, outputs, questions)

        config = project / "hotdocs.toml"
        assert config.is_file(), (extra, code, outputs)

        assert log_path.is_file(), "fake save_config was never called"
        calls = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        saves = [c for c in calls if c["call"] == "save_config"]
        assert saves, (extra, calls)
        assert any(
            Path(c["args"]["config_path"]).resolve() == config.resolve() for c in saves
        ), (extra, saves)

        data = tomllib.loads(config.read_text(encoding="utf-8"))
        assert run("validate", [data]) == [], (extra, data)