# hotdocs-criterion: sha256:b11b2befb4210ac2690cd83909df5e60e4cf65398c239278cb0cb4f8fc6ccacb
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

import generator


MODEL = "anthropic:claude-sonnet-5"
SPEC_BUNDLE_HASH = "sha256:" + "0" * 64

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


def make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    comp = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    comp.parent.mkdir(parents=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")
    return repo_root


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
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


def text_backend(text):
    def backend(prompt, model, **params):
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}
    return backend


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    root = make_repo(tmp_path)
    monkeypatch.chdir(root)
    return root


def assert_nothing_written_or_cached(repo_root):
    assert not (repo_root / "gen" / "widget-maker").exists()
    cache_manager = load_cache_manager()
    key = cache_manager.CacheKey(
        spec_bundle_hash=SPEC_BUNDLE_HASH,
        gate_inputs_hash="sha256:" + hashlib.sha256(
            json.dumps(sorted([]), sort_keys=True).encode("utf-8")
        ).hexdigest(),
        gate_version=generator.GATE_VERSION,
        model_pin=MODEL,
    )
    assert isinstance(cache_manager.get(key, repo_root=repo_root), cache_manager.Miss)
    stats = cache_manager.stats(repo_root=repo_root)
    assert field(stats, "entry_count") == 0


def test_network_error_is_model_call_error(repo_root):
    def backend(prompt, model, **params):
        raise ConnectionError("network unreachable")

    result = generator.generate(make_bundle(), MODEL, repo_root=repo_root, llm_backend=backend)

    assert field(result, "model_call_error") is not None
    assert field(result, "files") == {}
    assert field(result, "cache_hit") is False


def test_reply_with_no_files_is_empty_response(repo_root):
    text = "I cannot: the bundle omits X."
    result = generator.generate(
        make_bundle(), MODEL, repo_root=repo_root, llm_backend=text_backend(text)
    )

    error = field(result, "model_call_error")
    assert error is not None
    assert error["category"] == "empty_response"
    assert error["message"] == (
        "the model reply contained no files; it began:\nI cannot: the bundle omits X."
    )
    assert field(result, "files") == {}
    assert field(result, "cache_hit") is False
    assert_nothing_written_or_cached(repo_root)


def test_long_reply_with_no_files_is_truncated(repo_root):
    text = "a" * 4010
    result = generator.generate(
        make_bundle(), MODEL, repo_root=repo_root, llm_backend=text_backend(text)
    )

    error = field(result, "model_call_error")
    assert error is not None
    assert error["category"] == "empty_response"
    assert error["message"].endswith("\n[10 more characters]")
    assert error["message"] == (
        "the model reply contained no files; it began:\n"
        + "a" * 4000
        + "\n[10 more characters]"
    )
    assert field(result, "files") == {}
    assert field(result, "cache_hit") is False


def test_whitespace_reply_is_empty(repo_root):
    result = generator.generate(
        make_bundle(), MODEL, repo_root=repo_root, llm_backend=text_backend("  \n")
    )

    error = field(result, "model_call_error")
    assert dict(error) == {"category": "empty_response", "message": "the model reply was empty"}
    assert field(result, "files") == {}
    assert field(result, "cache_hit") is False
    assert_nothing_written_or_cached(repo_root)