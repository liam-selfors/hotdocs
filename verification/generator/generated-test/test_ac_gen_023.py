# hotdocs-criterion: sha256:762214208d70d8e724420d61212251be58736095cb55f590fc09adc0983cb065
import importlib.util
import re
import sys
from pathlib import Path

import pytest

import generator


COMPONENT_ID = "comp-widget-maker"
MODEL = "claude-sonnet-5"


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


class Bundle:
    def __init__(self):
        self.component_id = COMPONENT_ID
        self.spec_bundle_hash = "sha256:" + "0" * 64
        self.spec = "# Widget Maker\n\nMakes widgets."
        self.interface = "make_widget() -> str"
        self.constraints = ""
        self.dependency_interfaces = {}
        self.dependency_context = {}
        self.dependency_usage = {}
        self.vars = {}
        self.glossary = ""
        self.hint_code = None
        self.spec_bundle_parts = {}

    def __getitem__(self, key):
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key, default)

    def keys(self):
        return list(vars(self).keys())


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


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    root = tmp_path / "repo"
    comp = root / "specs" / "components" / "widget-maker"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD, encoding="utf-8")
    adapter_dir = root / "gen" / "kind-python"
    adapter_dir.mkdir(parents=True)
    (adapter_dir / "kind_python.py").write_text(PYTHON_ADAPTER, encoding="utf-8")
    return root


def nonce_of(prompt):
    return re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)


def begin(nonce, path):
    return "-----BEGIN FILE " + nonce + ": " + path + "-----\n"


def end_file(nonce):
    return "-----END FILE " + nonce + "-----\n"


def end_reply(nonce):
    return "-----END REPLY " + nonce + "-----\n"


def block(nonce, path, content):
    return begin(nonce, path) + content + end_file(nonce)


def make_backend(build_reply):
    def backend(prompt, model, **params):
        return {
            "text": build_reply(nonce_of(prompt)),
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }
    return backend


def run(repo_root, build_reply):
    return generator.generate(
        Bundle(), MODEL, repo_root=repo_root, llm_backend=make_backend(build_reply)
    )


def entry_count(repo_root):
    cache_manager = load_cache_manager()
    return field(cache_manager.stats(repo_root=repo_root), "entry_count")


def gen_dir(repo_root):
    return repo_root / "gen" / "widget-maker"


def written_files(repo_root):
    d = gen_dir(repo_root)
    if not d.exists():
        return []
    return [p for p in d.rglob("*") if p.is_file()]


def test_complete_block_without_end_reply_is_truncated(repo_root):
    result = run(
        repo_root,
        lambda n: block(n, "widget_maker.py", "def make_widget():\n    return 'w'\n"),
    )
    err = field(result, "model_call_error")
    assert err is not None
    assert field(err, "category") == "truncated_response"
    assert field(result, "files") == {}
    assert not gen_dir(repo_root).exists()
    assert entry_count(repo_root) == 0


def test_unterminated_file_block_with_end_reply_names_the_file(repo_root):
    result = run(
        repo_root,
        lambda n: block(n, "widget_maker.py", "x = 1\n")
        + begin(n, "helpers.py")
        + "y = 2\n"
        + end_reply(n),
    )
    err = field(result, "model_call_error")
    assert err is not None
    assert field(err, "category") == "truncated_response"
    assert "helpers.py" in field(err, "message")


def test_unterminated_file_block_without_end_reply_names_the_file(repo_root):
    result = run(
        repo_root,
        lambda n: block(n, "widget_maker.py", "x = 1\n")
        + begin(n, "helpers.py")
        + "y = 2\n",
    )
    err = field(result, "model_call_error")
    assert err is not None
    assert field(err, "category") == "truncated_response"
    assert "helpers.py" in field(err, "message")


def test_reply_without_any_file_block_is_empty_response(repo_root):
    result = run(repo_root, lambda n: "I cannot help with that.")
    err = field(result, "model_call_error")
    assert err is not None
    assert field(err, "category") == "empty_response"


def test_reply_without_module_is_missing_module(repo_root):
    result = run(
        repo_root,
        lambda n: block(n, "notes.py", "NOTE = 1\n") + end_reply(n),
    )
    err = field(result, "model_call_error")
    assert err is not None
    assert field(err, "category") == "missing_module"
    assert written_files(repo_root) == []
    assert entry_count(repo_root) == 0


def test_package_layout_is_accepted_and_written(repo_root):
    init_src = "from .core import make_widget\n"
    core_src = "def make_widget():\n    return 'w'\n"
    result = run(
        repo_root,
        lambda n: block(n, "widget_maker/__init__.py", init_src)
        + block(n, "widget_maker/core.py", core_src)
        + end_reply(n),
    )
    assert field(result, "model_call_error") is None
    init_path = gen_dir(repo_root) / "widget_maker" / "__init__.py"
    core_path = gen_dir(repo_root) / "widget_maker" / "core.py"
    assert init_path.is_file()
    assert core_path.is_file()
    assert init_path.read_text(encoding="utf-8") == init_src
    assert core_path.read_text(encoding="utf-8") == core_src