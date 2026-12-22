# hotdocs-criterion: sha256:6e18c0439f324b3f17c6272857dd2a4761adb675ca30fea7bc37b3a05a9117c2
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

import generator


MODEL = "mock-model"
RETRY_FEEDBACK = ["R-WIDGET-001"]
SPEC_BUNDLE_HASH = "sha256:" + hashlib.sha256(b"widget-maker bundle for AC-GEN-006").hexdigest()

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


def make_repo(root):
    root.mkdir(parents=True, exist_ok=True)
    adapter_dir = root / "gen" / "kind-python"
    adapter_dir.mkdir(parents=True, exist_ok=True)
    (adapter_dir / "kind_python.py").write_text(PYTHON_ADAPTER, encoding="utf-8")
    return root


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "spec": "# Widget Maker\n\nMakes widgets.",
        "interface": "# Library\n\n```\nmake() -> int\n```",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {},
    }


def make_key(cache_manager, retry_feedback, model):
    digest = hashlib.sha256(
        json.dumps(sorted(retry_feedback or []), sort_keys=True).encode("utf-8")
    ).hexdigest()
    return cache_manager.CacheKey(
        spec_bundle_hash=SPEC_BUNDLE_HASH,
        gate_inputs_hash="sha256:" + digest,
        gate_version=generator.GATE_VERSION,
        model_pin=model,
    )


def make_ok_backend(log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        text = (
            "Here is the code.\n"
            + "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            + "def make():\n"
            + "    return 1\n"
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def make_error_backend(log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        return {
            "text": None,
            "model": model,
            "backend": "mock",
            "model_call_error": {"category": "network", "message": "backend unreachable"},
        }

    return backend


def call_count(log_path):
    if not Path(log_path).exists():
        return 0
    return len([line for line in Path(log_path).read_text(encoding="utf-8").splitlines() if line.strip()])


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.chdir(tmp_path)


def test_generate_does_not_write_cache_and_commit_cache_does(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    log_path = tmp_path / "model_calls.log"
    cache_manager = load_cache_manager()
    key = make_key(cache_manager, RETRY_FEEDBACK, MODEL)

    assert isinstance(cache_manager.get(key, repo_root=repo_root), cache_manager.Miss)

    backend = make_ok_backend(log_path)
    result = generator.generate(
        make_bundle(), MODEL, list(RETRY_FEEDBACK), repo_root=repo_root, llm_backend=backend
    )

    assert call_count(log_path) == 1
    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    files = field(result, "files")
    assert files
    assert field(result, "cache_hit") is False

    # generate itself wrote nothing under the R-GEN-005 key.
    assert isinstance(cache_manager.get(key, repo_root=repo_root), cache_manager.Miss)

    generator.commit_cache(result, repo_root)

    stored = cache_manager.get(key, repo_root=repo_root)
    assert not isinstance(stored, cache_manager.Miss)
    assert field(stored, "gate_type") == "generator"

    # A second generate with the same inputs is a cache hit that never calls the model.
    before = call_count(log_path)
    second = generator.generate(
        make_bundle(), MODEL, list(RETRY_FEEDBACK), repo_root=repo_root, llm_backend=backend
    )
    assert call_count(log_path) == before
    assert field(second, "cache_hit") is True
    assert field(second, "files") == files
    assert field(second, "model_call_error") is None
    assert field(second, "refused") is None


def test_commit_cache_writes_nothing_for_model_call_error(tmp_path):
    repo_root = make_repo(tmp_path / "repo-error")
    log_path = tmp_path / "model_calls_error.log"
    cache_manager = load_cache_manager()
    key = make_key(cache_manager, RETRY_FEEDBACK, MODEL)

    backend = make_error_backend(log_path)
    result = generator.generate(
        make_bundle(), MODEL, list(RETRY_FEEDBACK), repo_root=repo_root, llm_backend=backend
    )

    assert field(result, "model_call_error") is not None
    assert not field(result, "files")
    assert field(result, "cache_hit") is False

    generator.commit_cache(result, repo_root)

    assert isinstance(cache_manager.get(key, repo_root=repo_root), cache_manager.Miss)
    assert field(cache_manager.stats(repo_root=repo_root), "entry_count") == 0