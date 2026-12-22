# hotdocs-criterion: sha256:becdd86e20c244b1a5c77f3fad555e2a048da5417e6cc0217ce4e2db53ec2276
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

import generator


COMPONENT_ID = "comp-widget-maker"
SLUG = "widget-maker"
MODEL = "mock-model"
SPEC_BUNDLE_HASH = "sha256:" + hashlib.sha256(b"widget-maker-spec-ac-gen-017").hexdigest()


PYTHON_ADAPTER = '''from pathlib import Path

KIND = "python"


def layout_errors(code_dir):
    return ["bad.py:1: SyntaxError: x"] if (Path(code_dir) / "bad.py").exists() else []


def provision(repo_root):
    return {"ok": True, "reason": "", "versions": {"python": "3.12"}, "lockfile_sha256": None, "interpreter": "/fake/python"}
'''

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
    path = base / "cache_manager.py" if (base / "cache_manager.py").is_file() else base / "cache_manager" / "__init__.py"
    return load_module(path, "cache_manager")


class Bundle(dict):
    """A SpecBundle-shaped mapping that also reads by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def make_bundle(hint_code):
    return Bundle(
        component_id=COMPONENT_ID,
        spec_bundle_hash=SPEC_BUNDLE_HASH,
        spec="# Widget Maker\n\nR-WIDGET-001 — make() MUST return 1.",
        interface="make() -> int",
        constraints="",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="",
        hint_code=hint_code,
        spec_bundle_parts={},
    )


def make_backend(log_path, files):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        parts = []
        for path in sorted(files):
            parts.append(
                "-----BEGIN FILE " + nonce + ": " + path + "-----\n"
                + files[path]
                + "-----END FILE " + nonce + "-----\n"
            )
        text = "".join(parts) + "-----END REPLY " + nonce + "-----\n"
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def call_count(log_path):
    p = Path(log_path)
    if not p.exists():
        return 0
    return len([line for line in p.read_text(encoding="utf-8").splitlines() if line.strip()])


def snapshot(directory):
    d = Path(directory)
    if not d.exists():
        return None
    return {
        str(p.relative_to(d)): p.read_bytes()
        for p in sorted(d.rglob("*"))
        if p.is_file()
    }


def cache_key(cache_manager):
    gate_inputs_hash = "sha256:" + hashlib.sha256(
        json.dumps(sorted([]), sort_keys=True).encode("utf-8")
    ).hexdigest()
    return cache_manager.CacheKey(
        spec_bundle_hash=SPEC_BUNDLE_HASH,
        gate_inputs_hash=gate_inputs_hash,
        gate_version=generator.GATE_VERSION,
        model_pin=MODEL,
    )


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    root = tmp_path / "repo"
    root.mkdir()
    adapter = root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    comp = root / "specs" / "components" / SLUG / "component.md"
    comp.parent.mkdir(parents=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")
    monkeypatch.chdir(root)
    saved = sys.modules.get("cache_manager")
    yield root
    if saved is None:
        sys.modules.pop("cache_manager", None)
    else:
        sys.modules["cache_manager"] = saved


def test_hint_mode_miss_returns_candidate_without_writing(repo_root, tmp_path):
    cache_manager = load_cache_manager()

    existing = {"widget_maker.py": "def make():\n    return 0\n"}
    gen_dir = repo_root / "gen" / SLUG
    gen_dir.mkdir(parents=True)
    for rel, content in existing.items():
        (gen_dir / rel).write_text(content, encoding="utf-8")
    before = snapshot(gen_dir)

    assert isinstance(cache_manager.get(cache_key(cache_manager), repo_root=repo_root), cache_manager.Miss)

    reply_files = {"widget_maker.py": "def make():\n    return 1\n"}
    log = tmp_path / "hint_calls.log"
    backend = make_backend(log, reply_files)

    result = generator.generate(
        make_bundle(dict(existing)), MODEL, repo_root=repo_root, llm_backend=backend
    )

    assert call_count(log) == 1
    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    assert field(result, "cache_hit") is False
    assert dict(field(result, "files")) == reply_files

    assert snapshot(gen_dir) == before

    assert isinstance(cache_manager.get(cache_key(cache_manager), repo_root=repo_root), cache_manager.Miss)
    assert field(cache_manager.stats(repo_root=repo_root), "entry_count") == 0


def test_hint_mode_cache_hit_returns_cached_without_model_call(repo_root, tmp_path):
    cache_manager = load_cache_manager()

    cold_files = {"widget_maker.py": "def make():\n    return 1\n"}
    cold_log = tmp_path / "cold_calls.log"
    cold_result = generator.generate(
        make_bundle(None), MODEL, repo_root=repo_root,
        llm_backend=make_backend(cold_log, cold_files),
    )
    assert call_count(cold_log) == 1
    assert dict(field(cold_result, "files")) == cold_files
    generator.commit_cache(cold_result, repo_root=repo_root)

    hit = cache_manager.get(cache_key(cache_manager), repo_root=repo_root)
    assert not isinstance(hit, cache_manager.Miss)

    gen_dir = repo_root / "gen" / SLUG
    before = snapshot(gen_dir)

    hint_log = tmp_path / "hint_calls.log"
    hint_backend = make_backend(hint_log, {"widget_maker.py": "def make():\n    return 2\n"})
    hint_code = dict(before_text for before_text in (
        (rel, content.decode("utf-8")) for rel, content in (before or {}).items()
    )) or dict(cold_files)

    result = generator.generate(
        make_bundle(hint_code), MODEL, repo_root=repo_root, llm_backend=hint_backend
    )

    assert call_count(hint_log) == 0
    assert field(result, "cache_hit") is True
    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    assert dict(field(result, "files")) == cold_files

    assert snapshot(gen_dir) == before