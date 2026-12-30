# hotdocs-criterion: sha256:6401a80d68f869c7c64ad43944317fa666e36bf33f16a7e832f2e1cea157dc34
"""AC-GEN-008: a model-call error, or a reply with no files, is reported as
model_call_error, distinct from generated code; nothing is written or cached."""

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

import generator


PYTHON_ADAPTER = (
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

MODEL = "claude-sonnet-5"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def load_tool_cache_manager():
    gen = next(p for p in Path(generator.__file__).resolve().parents if p.name == "gen")
    base = gen / "cache-manager"
    flat = base / "cache_manager.py"
    path = flat if flat.is_file() else base / "cache_manager" / "__init__.py"
    return load_module(path, "cache_manager")


class Bundle(dict):
    """A SpecBundle stand-in readable both as a mapping and by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def make_bundle():
    return Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + "a" * 64,
        spec="# Widget Maker\n\nMakes widgets.",
        interface="VALUE: int",
        constraints="",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="",
        hint_code=None,
        spec_bundle_parts={},
        indirect_code={},
        testing_hash="",
    )


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    root = tmp_path / "repo"
    adapter = root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    monkeypatch.chdir(root)
    return root


def text_backend(text, log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def error_backend(log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        raise ConnectionError("down")

    return backend


def calls(log_path):
    if not log_path.exists():
        return 0
    return len(log_path.read_text(encoding="utf-8").splitlines())


def assert_nothing_written_or_cached(repo_root, bundle):
    assert not (repo_root / "gen" / "widget-maker").exists()
    cache_manager = load_tool_cache_manager()
    stats = cache_manager.stats(repo_root=repo_root)
    assert field(stats, "entry_count") == 0
    key = cache_manager.CacheKey(
        spec_bundle_hash=field(bundle, "spec_bundle_hash"),
        gate_inputs_hash="sha256:" + hashlib.sha256(
            json.dumps(sorted([]), sort_keys=True).encode("utf-8")
        ).hexdigest(),
        gate_version=generator.GATE_VERSION,
        model_pin=MODEL,
    )
    assert isinstance(cache_manager.get(key, repo_root=repo_root), cache_manager.Miss)


def test_network_error_is_model_call_error(repo_root, tmp_path):
    log = tmp_path / "calls.log"
    bundle = make_bundle()
    result = generator.generate(bundle, MODEL, repo_root=repo_root, llm_backend=error_backend(log))
    assert calls(log) >= 1
    err = field(result, "model_call_error")
    assert err is not None
    assert field(err, "category") == "network"
    assert dict(field(result, "files")) == {}
    assert field(result, "cache_hit") is False
    assert field(result, "refused") is None


def test_reply_with_no_files_is_empty_response(repo_root, tmp_path):
    log = tmp_path / "calls.log"
    bundle = make_bundle()
    text = "I cannot: the bundle omits X."
    result = generator.generate(bundle, MODEL, repo_root=repo_root, llm_backend=text_backend(text, log))
    assert calls(log) >= 1
    err = field(result, "model_call_error")
    assert err is not None
    assert field(err, "category") == "empty_response"
    assert field(err, "message") == (
        "the model reply contained no files; it began:\n" + "I cannot: the bundle omits X."
    )
    assert dict(field(result, "files")) == {}
    assert field(result, "cache_hit") is False
    assert_nothing_written_or_cached(repo_root, bundle)


def test_long_reply_with_no_files_is_truncated(repo_root, tmp_path):
    log = tmp_path / "calls.log"
    bundle = make_bundle()
    text = "a" * 4010
    result = generator.generate(bundle, MODEL, repo_root=repo_root, llm_backend=text_backend(text, log))
    assert calls(log) >= 1
    err = field(result, "model_call_error")
    assert err is not None
    assert field(err, "category") == "empty_response"
    message = field(err, "message")
    assert message.endswith("\n[10 more characters]")
    assert message == (
        "the model reply contained no files; it began:\n" + "a" * 4000 + "\n[10 more characters]"
    )
    assert dict(field(result, "files")) == {}
    assert field(result, "cache_hit") is False


def test_whitespace_reply_is_empty(repo_root, tmp_path):
    log = tmp_path / "calls.log"
    bundle = make_bundle()
    result = generator.generate(bundle, MODEL, repo_root=repo_root, llm_backend=text_backend("  \n", log))
    assert calls(log) >= 1
    err = field(result, "model_call_error")
    assert dict(err) == {"category": "empty_response", "message": "the model reply was empty"}
    assert dict(field(result, "files")) == {}
    assert field(result, "cache_hit") is False
    assert_nothing_written_or_cached(repo_root, bundle)