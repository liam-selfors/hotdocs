# hotdocs-criterion: sha256:0c17afd49d0574f7cb0146a6b2b7475783744820b9ff064f778b12bec11f9661
import dataclasses
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

import generator


MODEL = "mock:model-6"
RETRY_FEEDBACK = ["R-FOO-003"]
BUNDLE_HASH = "sha256:" + "a" * 64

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
    path = base / "cache_manager.py" if (base / "cache_manager.py").is_file() else base / "cache_manager" / "__init__.py"
    return load_module(path, "test_ac_gen_006_cache_manager")


class Bundle:
    def __init__(self):
        self.component_id = "comp-widget-maker"
        self.spec_bundle_hash = BUNDLE_HASH
        self.spec = "# Widget Maker\n\nMakes widgets."
        self.interface = "VALUE: int"
        self.constraints = "None."
        self.dependency_interfaces = {}
        self.dependency_context = {}
        self.dependency_usage = {}
        self.vars = {}
        self.glossary = ""
        self.hint_code = None
        self.spec_bundle_parts = {}
        self.indirect_code = {}
        self.testing_hash = ""

    def _fields(self):
        return [
            "component_id", "spec_bundle_hash", "spec", "interface", "constraints",
            "dependency_interfaces", "dependency_context", "dependency_usage", "vars",
            "glossary", "hint_code", "spec_bundle_parts", "indirect_code", "testing_hash",
        ]

    def __getitem__(self, key):
        if key not in self._fields():
            raise KeyError(key)
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key) if key in self._fields() else default

    def keys(self):
        return list(self._fields())

    def __iter__(self):
        return iter(self._fields())

    def __contains__(self, key):
        return key in self._fields()

    def __len__(self):
        return len(self._fields())


def make_repo(root):
    adapter = root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    return root


def make_backend(log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "VALUE = 1\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}
    return backend


def failing_backend(prompt, model, **params):
    raise ConnectionError("down")


def calls(log_path):
    if not Path(log_path).exists():
        return 0
    return len(Path(log_path).read_text(encoding="utf-8").splitlines())


def make_key(cache_manager, retry_feedback, model):
    digest = hashlib.sha256(
        json.dumps(sorted(retry_feedback or []), sort_keys=True).encode("utf-8")
    ).hexdigest()
    return cache_manager.CacheKey(
        spec_bundle_hash=BUNDLE_HASH,
        gate_inputs_hash="sha256:" + digest,
        gate_version=generator.GATE_VERSION,
        model_pin=model,
    )


@pytest.fixture(autouse=True)
def _no_store_url(monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)


def test_generate_does_not_write_and_commit_cache_does(tmp_path):
    cache_manager = load_cache_manager()
    repo_root = make_repo(tmp_path / "repo")
    log_path = tmp_path / "model_calls.log"
    backend = make_backend(log_path)
    key = make_key(cache_manager, RETRY_FEEDBACK, MODEL)

    assert isinstance(cache_manager.get(key, repo_root=repo_root), cache_manager.Miss)

    result = generator.generate(
        Bundle(), MODEL, list(RETRY_FEEDBACK), repo_root=repo_root, llm_backend=backend
    )
    assert calls(log_path) == 1
    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    files = field(result, "files")
    assert files
    assert field(result, "cache_hit") is False

    # generate() itself wrote nothing to the cache.
    assert isinstance(cache_manager.get(key, repo_root=repo_root), cache_manager.Miss)
    assert field(cache_manager.stats(repo_root=repo_root), "entry_count") == 0

    generator.commit_cache(result, repo_root)

    stored = cache_manager.get(key, repo_root=repo_root)
    assert not isinstance(stored, cache_manager.Miss)
    assert field(stored, "gate_type") == "generator"
    payload = field(stored, "payload")
    assert field(payload, "files") == files

    second = generator.generate(
        Bundle(), MODEL, list(RETRY_FEEDBACK), repo_root=repo_root, llm_backend=backend
    )
    assert calls(log_path) == 1
    assert field(second, "cache_hit") is True
    assert field(second, "files") == files
    assert field(second, "model_call_error") is None


def test_commit_cache_writes_nothing_for_model_call_error(tmp_path):
    cache_manager = load_cache_manager()
    repo_root = make_repo(tmp_path / "repo")
    key = make_key(cache_manager, RETRY_FEEDBACK, MODEL)

    result = generator.generate(
        Bundle(), MODEL, list(RETRY_FEEDBACK), repo_root=repo_root, llm_backend=failing_backend
    )
    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == "network"

    generator.commit_cache(result, repo_root)

    assert isinstance(cache_manager.get(key, repo_root=repo_root), cache_manager.Miss)
    assert field(cache_manager.stats(repo_root=repo_root), "entry_count") == 0


def test_commit_cache_writes_nothing_for_files_with_model_call_error(tmp_path):
    cache_manager = load_cache_manager()
    repo_root = make_repo(tmp_path / "repo")
    log_path = tmp_path / "model_calls.log"
    key = make_key(cache_manager, RETRY_FEEDBACK, MODEL)

    good = generator.generate(
        Bundle(), MODEL, list(RETRY_FEEDBACK), repo_root=repo_root, llm_backend=make_backend(log_path)
    )
    assert field(good, "files")
    bad = dataclasses.replace(
        good, model_call_error={"category": "network", "message": "down"}
    )

    generator.commit_cache(bad, repo_root)

    assert isinstance(cache_manager.get(key, repo_root=repo_root), cache_manager.Miss)
    assert field(cache_manager.stats(repo_root=repo_root), "entry_count") == 0