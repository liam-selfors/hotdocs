# hotdocs-criterion: sha256:9cb3109b409f5ccd56e63576db88e3ee330825119d56f5c30658e047ac0c034b
import importlib.util
import re
import sys
from pathlib import Path

import pytest

import generator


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
    path = base / "cache_manager.py" if (base / "cache_manager.py").is_file() else base / "cache_manager" / "__init__.py"
    return load_module(path, "cache_manager")


def make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(FAKE_PYTHON_ADAPTER, encoding="utf-8")
    return repo_root


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "spec": "# Widget Maker\n\nMakes widgets.",
        "interface": "# Library\n\nVALUE: int",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {},
        "indirect_code": {},
        "testing_hash": "",
    }


def begin_line(nonce, path):
    return "-----BEGIN FILE " + nonce + ": " + path + "-----\n"


def end_file_line(nonce):
    return "-----END FILE " + nonce + "-----\n"


def end_reply_line(nonce):
    return "-----END REPLY " + nonce + "-----\n"


def block(nonce, path, text):
    return begin_line(nonce, path) + text + "\n" + end_file_line(nonce)


def make_backend(build_reply):
    def backend(prompt, model, **params):
        match = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt)
        nonce = match.group(1) if match else "0" * 32
        return {"text": build_reply(nonce), "model": model, "backend": "mock", "model_call_error": None}

    return backend


@pytest.fixture(autouse=True)
def _no_cache_store(monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)


def run(repo_root, build_reply):
    return generator.generate(
        make_bundle(),
        "claude-sonnet-5",
        None,
        repo_root=repo_root,
        llm_backend=make_backend(build_reply),
    )


def assert_nothing_cached(repo_root):
    cache_manager = load_cache_manager()
    stats = cache_manager.stats(repo_root=repo_root)
    assert field(stats, "entry_count") == 0


def error_of(result):
    error = field(result, "model_call_error")
    assert error is not None
    return error


def test_complete_block_without_end_reply_is_truncated(tmp_path):
    repo_root = make_repo(tmp_path)

    def build(nonce):
        return block(nonce, "widget_maker.py", "VALUE = 1")

    result = run(repo_root, build)
    error = error_of(result)
    assert field(error, "category") == "truncated_response"
    assert field(result, "files") == {}
    assert not (repo_root / "gen" / "widget-maker").exists()
    assert_nothing_cached(repo_root)


def test_unclosed_file_block_with_end_reply_names_file(tmp_path):
    repo_root = make_repo(tmp_path)

    def build(nonce):
        return (
            block(nonce, "widget_maker.py", "VALUE = 1")
            + begin_line(nonce, "helpers.py")
            + "X = 1\n"
            + end_reply_line(nonce)
        )

    result = run(repo_root, build)
    error = error_of(result)
    assert field(error, "category") == "truncated_response"
    assert "helpers.py" in field(error, "message")
    assert field(result, "files") == {}
    assert not (repo_root / "gen" / "widget-maker").exists()


def test_unclosed_file_block_without_end_reply_names_file(tmp_path):
    repo_root = make_repo(tmp_path)

    def build(nonce):
        return (
            block(nonce, "widget_maker.py", "VALUE = 1")
            + begin_line(nonce, "helpers.py")
            + "X = 1\n"
        )

    result = run(repo_root, build)
    error = error_of(result)
    assert field(error, "category") == "truncated_response"
    assert "helpers.py" in field(error, "message")
    assert field(result, "files") == {}
    assert not (repo_root / "gen" / "widget-maker").exists()


def test_reply_with_no_file_block_is_empty_response(tmp_path):
    repo_root = make_repo(tmp_path)

    def build(nonce):
        return "I cannot help with that."

    result = run(repo_root, build)
    error = error_of(result)
    assert field(error, "category") == "empty_response"
    assert field(result, "files") == {}
    assert not (repo_root / "gen" / "widget-maker").exists()


def test_reply_without_module_is_missing_module(tmp_path):
    repo_root = make_repo(tmp_path)

    def build(nonce):
        return block(nonce, "notes.py", "NOTE = 1") + end_reply_line(nonce)

    result = run(repo_root, build)
    error = error_of(result)
    assert field(error, "category") == "missing_module"
    assert field(result, "files") == {}
    assert not (repo_root / "gen" / "widget-maker").exists()
    assert_nothing_cached(repo_root)


def test_package_reply_is_accepted_and_written(tmp_path):
    repo_root = make_repo(tmp_path)

    def build(nonce):
        return (
            block(nonce, "widget_maker/__init__.py", "VALUE = 1")
            + block(nonce, "widget_maker/core.py", "CORE = 2")
            + end_reply_line(nonce)
        )

    result = run(repo_root, build)
    assert field(result, "model_call_error") is None
    files = field(result, "files")
    assert files.get("widget_maker/__init__.py") == "VALUE = 1\n"
    assert files.get("widget_maker/core.py") == "CORE = 2\n"
    out = repo_root / "gen" / "widget-maker"
    assert (out / "widget_maker" / "__init__.py").read_text(encoding="utf-8") == "VALUE = 1\n"
    assert (out / "widget_maker" / "core.py").read_text(encoding="utf-8") == "CORE = 2\n"