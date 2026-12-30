# hotdocs-criterion: sha256:4393aaaa841ff67a4a22e83ec9796c7e5a347fad2c769ce5e28d8e26bdfa31cf
"""AC-GEN-017 (R-GEN-016): hint mode writes nothing to gen/<component>/ and
commit_cache never writes a hint-mode result to the cache; a cache hit is
still read in hint mode."""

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
SLUG = "widget-maker"
BUNDLE_HASH = "sha256:" + "a" * 64
HINT_FILES = {"widget_maker.py": "VALUE = 1\n"}

PYTHON_ADAPTER_SOURCE = (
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


class Bundle(dict):
    """A SpecBundle stand-in readable both as a mapping and by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def make_hint_bundle():
    return Bundle(
        component_id=COMPONENT_ID,
        spec_bundle_hash=BUNDLE_HASH,
        spec="# Widget Maker\n\nMakes widgets.",
        interface="VALUE: int",
        constraints="None.",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="",
        hint_code=dict(HINT_FILES),
        spec_bundle_parts={},
        indirect_code={},
        testing_hash="",
    )


def snapshot(directory):
    directory = Path(directory)
    if not directory.exists():
        return None
    entries = {}
    for p in sorted(directory.rglob("*")):
        rel = str(p.relative_to(directory))
        entries[rel] = p.read_bytes() if p.is_file() else "<dir>"
    return entries


def make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(PYTHON_ADAPTER_SOURCE, encoding="utf-8")
    comp_dir = repo_root / "gen" / SLUG
    comp_dir.mkdir(parents=True)
    for rel, text in HINT_FILES.items():
        (comp_dir / rel).write_text(text, encoding="utf-8")
    return repo_root


def make_mock(log_path, content):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            + content + "\n"
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def make_key(cache_manager):
    gate_inputs_hash = "sha256:" + hashlib.sha256(
        json.dumps(sorted([]), sort_keys=True).encode("utf-8")
    ).hexdigest()
    return cache_manager.CacheKey(
        spec_bundle_hash=BUNDLE_HASH,
        gate_inputs_hash=gate_inputs_hash,
        gate_version=generator.GATE_VERSION,
        model_pin=MODEL,
    )


def call_count(log_path):
    if not Path(log_path).exists():
        return 0
    return len(Path(log_path).read_text(encoding="utf-8").splitlines())


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_hint_mode_miss_writes_nothing_even_after_commit_cache(env):
    tmp_path = env
    repo_root = make_repo(tmp_path)
    cache_manager = load_cache_manager()
    log_path = tmp_path / "model_calls.log"
    comp_dir = repo_root / "gen" / SLUG

    assert field(cache_manager.stats(repo_root=repo_root), "entry_count") == 0
    assert isinstance(cache_manager.get(make_key(cache_manager), repo_root=repo_root), cache_manager.Miss)
    before = snapshot(comp_dir)

    result = generator.generate(
        make_hint_bundle(), MODEL, None,
        repo_root=repo_root, llm_backend=make_mock(log_path, "VALUE = 2"),
    )

    assert call_count(log_path) == 1
    assert field(result, "cache_hit") is False
    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    assert field(result, "files") == {"widget_maker.py": "VALUE = 2\n"}

    assert snapshot(comp_dir) == before
    assert field(cache_manager.stats(repo_root=repo_root), "entry_count") == 0
    assert isinstance(cache_manager.get(make_key(cache_manager), repo_root=repo_root), cache_manager.Miss)

    generator.commit_cache(result, repo_root)

    assert snapshot(comp_dir) == before
    assert field(cache_manager.stats(repo_root=repo_root), "entry_count") == 0
    assert isinstance(cache_manager.get(make_key(cache_manager), repo_root=repo_root), cache_manager.Miss)


def test_hint_mode_returns_cached_cold_result_without_model_call(env):
    tmp_path = env
    repo_root = make_repo(tmp_path)
    cache_manager = load_cache_manager()
    log_path = tmp_path / "model_calls.log"
    comp_dir = repo_root / "gen" / SLUG

    cached_files = {"widget_maker.py": "VALUE = 3\n"}
    cache_manager.put(
        make_key(cache_manager),
        cache_manager.CachedResult(
            gate_type="generator",
            payload={
                "component_id": COMPONENT_ID,
                "model": MODEL,
                "prompt_version": "v12",
                "files": dict(cached_files),
            },
            stored_at=cache_manager.now_iso(),
        ),
        repo_root=repo_root,
    )
    assert not isinstance(cache_manager.get(make_key(cache_manager), repo_root=repo_root), cache_manager.Miss)
    entries_before = field(cache_manager.stats(repo_root=repo_root), "entry_count")
    before = snapshot(comp_dir)

    result = generator.generate(
        make_hint_bundle(), MODEL, None,
        repo_root=repo_root, llm_backend=make_mock(log_path, "VALUE = 9"),
    )

    assert call_count(log_path) == 0
    assert field(result, "cache_hit") is True
    assert field(result, "files") == cached_files
    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    assert snapshot(comp_dir) == before
    assert field(cache_manager.stats(repo_root=repo_root), "entry_count") == entries_before