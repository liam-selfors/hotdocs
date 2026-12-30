# hotdocs-criterion: sha256:00b7a4d96e25bc8f9aca93c106b88b69b94c311c6dcfb370eb2d004a51f0e567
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


FAKE_KIND_ADAPTER = '''from pathlib import Path

KIND = "fake"


def layout_errors(asset_file):
    return ["bad"] if "bad" in Path(asset_file).read_text(encoding="utf-8") else []


def provision(repo_root):
    if (Path(repo_root) / "NO_ENV").exists():
        return {"ok": False, "reason": "fake needs fakeprog >= 2", "versions": {}, "lockfile_sha256": None}
    return {"ok": True, "reason": "", "versions": {"fakeprog": "2.0.0"}, "lockfile_sha256": None}
'''

FAKE_PYTHON_ADAPTER = '''from pathlib import Path

KIND = "python"


def layout_errors(code_dir):
    return ["bad.py:1: SyntaxError: x"] if (Path(code_dir) / "bad.py").exists() else []


def provision(repo_root):
    return {"ok": True, "reason": "", "versions": {"python": "3.12"}, "lockfile_sha256": None, "interpreter": "/fake/python"}
'''

DEFINITION_SECTIONS = [
    "Layout",
    "Environment",
    "Surface",
    "Running criteria",
    "Strength check",
    "Test author guidance",
    "Generator guidance",
]


def component_md(kind):
    return (
        "---\n"
        "id: comp-widget-maker\n"
        "title: Widget Maker\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: false\n"
        "assets: [" + kind + ":static/app.txt]\n"
        "---\n"
        "\n"
        "# Widget Maker\n"
    )


def plant_repo(repo_root, kind="fake"):
    comp_dir = repo_root / "specs" / "components" / SLUG
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(component_md(kind), encoding="utf-8")

    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True)
    definition = "# Fake\n"
    for title in DEFINITION_SECTIONS:
        definition += "\n## " + title + "\n\nx\n"
    (arch / "asset-kind-fake.md").write_text(definition, encoding="utf-8")

    fake_dir = repo_root / "gen" / "kind-fake"
    fake_dir.mkdir(parents=True)
    (fake_dir / "kind_fake.py").write_text(FAKE_KIND_ADAPTER, encoding="utf-8")

    py_dir = repo_root / "gen" / "kind-python"
    py_dir.mkdir(parents=True)
    (py_dir / "kind_python.py").write_text(FAKE_PYTHON_ADAPTER, encoding="utf-8")


class Bundle:
    def __init__(self, **kwargs):
        self._data = dict(kwargs)
        for key, value in kwargs.items():
            setattr(self, key, value)

    def __getitem__(self, key):
        return self._data[key]

    def get(self, key, default=None):
        return self._data.get(key, default)

    def keys(self):
        return self._data.keys()

    def __iter__(self):
        return iter(self._data)

    def __len__(self):
        return len(self._data)

    def __contains__(self, key):
        return key in self._data


SPEC_BUNDLE_HASH = "sha256:" + "a" * 64


def make_bundle():
    return Bundle(
        component_id=COMPONENT_ID,
        spec_bundle_hash=SPEC_BUNDLE_HASH,
        spec="# Widget Maker\n\nMakes widgets.",
        interface="A module widget_maker and an asset static/app.txt.",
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


def make_backend(blocks):
    def backend(prompt, model, **params):
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        lines = []
        for path, content in blocks:
            lines.append("-----BEGIN FILE " + nonce + ": " + path + "-----")
            lines.append(content)
            lines.append("-----END FILE " + nonce + "-----")
        lines.append("-----END REPLY " + nonce + "-----")
        reply = "\n".join(lines) + "\n"
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def load_cache_manager():
    gen = next(p for p in Path(generator.__file__).resolve().parents if p.name == "gen")
    base = gen / "cache-manager"
    path = base / "cache_manager.py" if (base / "cache_manager.py").is_file() else base / "cache_manager" / "__init__.py"
    return load_module(path, "cache_manager")


def assert_nothing_cached(repo_root):
    cache_manager = load_cache_manager()
    gate_inputs_hash = "sha256:" + hashlib.sha256(
        json.dumps(sorted([]), sort_keys=True).encode("utf-8")
    ).hexdigest()
    key = cache_manager.CacheKey(
        spec_bundle_hash=SPEC_BUNDLE_HASH,
        gate_inputs_hash=gate_inputs_hash,
        gate_version=generator.GATE_VERSION,
        model_pin=MODEL,
    )
    got = cache_manager.get(key, repo_root=repo_root)
    assert isinstance(got, cache_manager.Miss)
    assert field(cache_manager.stats(repo_root=repo_root), "entry_count") == 0


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    root = tmp_path / "repo"
    root.mkdir()
    monkeypatch.chdir(root)
    return root


def test_missing_declared_asset(repo_root):
    plant_repo(repo_root)
    result = generator.generate(
        make_bundle(), MODEL, repo_root=repo_root,
        llm_backend=make_backend([("widget_maker.py", "A = 1")]),
    )
    assert field(result, "model_call_error") == {
        "category": "missing_asset",
        "message": "missing asset: static/app.txt",
    }
    assert field(result, "files") == {}
    assert not (repo_root / "gen" / SLUG).exists()
    assert_nothing_cached(repo_root)


def test_asset_layout_error(repo_root):
    plant_repo(repo_root)
    result = generator.generate(
        make_bundle(), MODEL, repo_root=repo_root,
        llm_backend=make_backend([("widget_maker.py", "A = 1"), ("static/app.txt", "bad")]),
    )
    assert field(result, "model_call_error") == {
        "category": "malformed_layout",
        "message": "static/app.txt: bad",
    }
    assert field(result, "files") == {}
    assert not (repo_root / "gen" / SLUG).exists()
    assert_nothing_cached(repo_root)


def test_valid_asset_with_slug_prefix(repo_root):
    plant_repo(repo_root)
    result = generator.generate(
        make_bundle(), MODEL, repo_root=repo_root,
        llm_backend=make_backend([
            ("widget_maker.py", "A = 1"),
            ("widget-maker/static/app.txt", "ok"),
        ]),
    )
    assert field(result, "model_call_error") is None
    assert field(result, "files") == {"widget_maker.py": "A = 1\n", "static/app.txt": "ok\n"}
    written = repo_root / "gen" / SLUG / "static" / "app.txt"
    assert written.is_file()
    assert written.read_bytes() == b"ok\n"


def test_unknown_asset_kind(repo_root):
    plant_repo(repo_root, kind="nosuchkind")
    result = generator.generate(
        make_bundle(), MODEL, repo_root=repo_root,
        llm_backend=make_backend([("widget_maker.py", "A = 1"), ("static/app.txt", "ok")]),
    )
    assert field(result, "model_call_error") == {
        "category": "environment",
        "message": "unknown asset kind: nosuchkind",
    }
    assert field(result, "files") == {}
    assert not (repo_root / "gen" / SLUG).exists()
    assert_nothing_cached(repo_root)