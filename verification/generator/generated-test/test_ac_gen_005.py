# hotdocs-criterion: sha256:6d94655fdaca3042351a245c0785ba248e79163181938a6526302fd7958f98f0
"""AC-GEN-005: a cache hit returns the cached result and never calls the model (R-GEN-005)."""

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

import generator


MODEL = "claude-sonnet-5"
COMPONENT_ID = "comp-widget-maker"
SPEC_BUNDLE_HASH = "sha256:" + hashlib.sha256(b"ac-gen-005 widget-maker bundle").hexdigest()


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def load_cache_manager():
    gen = next(p for p in Path(generator.__file__).resolve().parents if p.name == "gen")
    base = gen / "cache-manager"
    flat = base / "cache_manager.py"
    path = flat if flat.is_file() else base / "cache_manager" / "__init__.py"
    return load_module(path, "cache_manager")


FAKE_PYTHON_ADAPTER = (
    "from pathlib import Path\n"
    "\n"
    "KIND = \"python\"\n"
    "\n"
    "\n"
    "def layout_errors(code_dir):\n"
    "    return [\"bad.py:1: SyntaxError: x\"] if (Path(code_dir) / \"bad.py\").exists() else []\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {\"python\": \"3.12\"}, \"lockfile_sha256\": None, \"interpreter\": \"/fake/python\"}\n"
)

COMPONENT_MD = (
    "---\n"
    "id: comp-widget-maker\n"
    "title: Widget Maker\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "sealed: false\n"
    "---\n"
    "\n"
    "# Widget Maker\n"
)


def make_repo(root):
    adapter = root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(FAKE_PYTHON_ADAPTER, encoding="utf-8")
    comp = root / "specs" / "components" / "widget-maker" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")


def make_bundle():
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "spec": "# Widget Maker\n\nMakes widgets.",
        "interface": "make_widget() -> str",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {},
    }


def make_mock_model(log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        text = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "def make_widget():\n"
            "    return 'fresh'\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


@pytest.mark.parametrize(
    "retry_feedback",
    [None, ["R-GEN-002", "R-GEN-001"]],
)
def test_cache_hit_returns_cached_result_without_model_call(tmp_path, monkeypatch, retry_feedback):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    make_repo(repo_root)
    log_path = tmp_path / "model_calls.log"

    cache_manager = load_cache_manager()

    gate_inputs_hash = "sha256:" + hashlib.sha256(
        json.dumps(sorted(retry_feedback or []), sort_keys=True).encode("utf-8")
    ).hexdigest()
    key = cache_manager.CacheKey(
        spec_bundle_hash=SPEC_BUNDLE_HASH,
        gate_inputs_hash=gate_inputs_hash,
        gate_version=generator.GATE_VERSION,
        model_pin=MODEL,
    )

    cached_files = {"widget_maker.py": "def make_widget():\n    return 'cached'\n"}
    payload = {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "model": MODEL,
        "prompt_version": generator.PROMPT_VERSION,
        "cache_hit": False,
        "files": dict(cached_files),
        "model_call_error": None,
        "refused": None,
        "retry_feedback": list(retry_feedback) if retry_feedback is not None else None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    cached = cache_manager.CachedResult(
        gate_type="generator",
        payload=payload,
        stored_at=cache_manager.now_iso(),
    )
    cache_manager.put(key, cached, repo_root=repo_root)

    pre = cache_manager.get(key, repo_root=repo_root)
    assert not isinstance(pre, cache_manager.Miss), "fixture failed to pre-populate the cache"

    result = generator.generate(
        make_bundle(),
        MODEL,
        list(retry_feedback) if retry_feedback is not None else None,
        repo_root=repo_root,
        llm_backend=make_mock_model(log_path),
    )

    # The mock model is never called.
    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert calls == []

    # The cached result is returned.
    assert field(result, "cache_hit") is True
    assert dict(field(result, "files")) == cached_files
    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "model") == MODEL
    assert field(result, "prompt_version") == generator.PROMPT_VERSION