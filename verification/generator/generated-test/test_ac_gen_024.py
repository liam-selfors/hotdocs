# hotdocs-criterion: sha256:1fa43620b8597e92b580d2a2fb98301c228620546623b0616b0d0496be388d44
import importlib.util
import re
import sys
from pathlib import Path

import generator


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
    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def make_bundle(hash_char):
    return Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + hash_char * 64,
        spec="# Widget Maker",
        interface="widget interface",
        constraints="",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="",
        hint_code=None,
        spec_bundle_parts={},
    )


def plant_repo(repo_root, kind="fake"):
    comp_dir = repo_root / "specs" / "components" / "widget-maker"
    comp_dir.mkdir(parents=True)
    component_md = (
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
    (comp_dir / "component.md").write_text(component_md, encoding="utf-8")

    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True)
    definition = "# Fake\n"
    for title in DEFINITION_SECTIONS:
        definition = definition + "\n## " + title + "\nx\n"
    (arch / "asset-kind-fake.md").write_text(definition, encoding="utf-8")

    fake_dir = repo_root / "gen" / "kind-fake"
    fake_dir.mkdir(parents=True)
    (fake_dir / "kind_fake.py").write_text(FAKE_KIND_ADAPTER, encoding="utf-8")

    py_dir = repo_root / "gen" / "kind-python"
    py_dir.mkdir(parents=True)
    (py_dir / "kind_python.py").write_text(FAKE_PYTHON_ADAPTER, encoding="utf-8")


def make_backend(blocks):
    def backend(prompt, model, **params):
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = "Here are the files.\n"
        for path, content in blocks:
            reply = reply + "-----BEGIN FILE " + nonce + ": " + path + "-----\n"
            reply = reply + content + "\n"
            reply = reply + "-----END FILE " + nonce + "-----\n"
        reply = reply + "-----END REPLY " + nonce + "-----\n"
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def assert_nothing_cached(repo_root):
    cache_manager = load_cache_manager()
    stats = cache_manager.stats(repo_root=repo_root)
    assert field(stats, "entry_count") == 0


def test_missing_asset(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_repo(repo_root)
    backend = make_backend([("widget_maker.py", "A = 1")])

    result = generator.generate(make_bundle("1"), "mock-model", repo_root=repo_root, llm_backend=backend)

    assert field(result, "model_call_error") == {
        "category": "missing_asset",
        "message": "missing asset: static/app.txt",
    }
    assert field(result, "files") == {}
    assert not (repo_root / "gen" / "widget-maker").exists()
    assert_nothing_cached(repo_root)


def test_layout_error_from_asset_adapter(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_repo(repo_root)
    backend = make_backend([("widget_maker.py", "A = 1"), ("static/app.txt", "bad")])

    result = generator.generate(make_bundle("2"), "mock-model", repo_root=repo_root, llm_backend=backend)

    assert field(result, "model_call_error") == {
        "category": "malformed_layout",
        "message": "static/app.txt: bad",
    }
    assert field(result, "files") == {}
    assert not (repo_root / "gen" / "widget-maker").exists()
    assert_nothing_cached(repo_root)


def test_valid_reply_with_prefixed_asset_path(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_repo(repo_root)
    backend = make_backend([("widget_maker.py", "A = 1"), ("widget-maker/static/app.txt", "ok")])

    result = generator.generate(make_bundle("3"), "mock-model", repo_root=repo_root, llm_backend=backend)

    assert field(result, "model_call_error") is None
    assert field(result, "files") == {"widget_maker.py": "A = 1\n", "static/app.txt": "ok\n"}
    asset = repo_root / "gen" / "widget-maker" / "static" / "app.txt"
    assert asset.is_file()
    assert asset.read_text(encoding="utf-8") == "ok\n"


def test_unknown_asset_kind_is_environment(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_repo(repo_root, kind="nosuchkind")
    backend = make_backend([("widget_maker.py", "A = 1"), ("static/app.txt", "ok")])

    result = generator.generate(make_bundle("4"), "mock-model", repo_root=repo_root, llm_backend=backend)

    assert field(result, "model_call_error") == {
        "category": "environment",
        "message": "unknown asset kind: nosuchkind",
    }
    assert field(result, "files") == {}
    assert not (repo_root / "gen" / "widget-maker").exists()
    assert_nothing_cached(repo_root)