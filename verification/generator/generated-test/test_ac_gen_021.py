# hotdocs-criterion: sha256:cedffdfea360346a11bac75c5c6e64d62916e3e0a54813f691c8fe2f3ca3a623
import re
import dataclasses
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

COMPONENT_MD = (
    "---\n"
    "id: comp-foo-bar\n"
    "title: Foo Bar\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "sealed: false\n"
    "---\n"
    "\n"
    "# Foo Bar\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@dataclasses.dataclass
class FakeSpecBundle:
    component_id: str
    spec_bundle_hash: str
    spec: str
    interface: str
    constraints: str
    dependency_interfaces: dict = dataclasses.field(default_factory=dict)
    dependency_context: dict = dataclasses.field(default_factory=dict)
    dependency_usage: dict = dataclasses.field(default_factory=dict)
    vars: dict = dataclasses.field(default_factory=dict)
    glossary: str = ""
    hint_code: object = None
    spec_bundle_parts: dict = dataclasses.field(default_factory=dict)

    def __getitem__(self, key):
        if key not in self.keys():
            raise KeyError(key)
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key) if key in self.keys() else default

    def keys(self):
        return [f.name for f in dataclasses.fields(self)]

    def __iter__(self):
        return iter(self.keys())

    def __len__(self):
        return len(self.keys())

    def __contains__(self, key):
        return key in self.keys()

    def items(self):
        return [(k, getattr(self, k)) for k in self.keys()]

    def values(self):
        return [getattr(self, k) for k in self.keys()]


def _setup_repo(repo_root):
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    comp = repo_root / "specs" / "components" / "foo-bar" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")


def test_ac_gen_021_redundant_prefix_stripped(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _setup_repo(repo_root)
    monkeypatch.chdir(repo_root)

    call_log = tmp_path / "mock_calls.log"

    returned = [
        ("foo-bar/foo_bar.py", "X = 1\n"),
        ("gen/foo-bar/helpers/__init__.py", "Y = 2\n"),
        ("foo_bar_extra.py", "Z = 3\n"),
    ]

    def mock_backend(prompt, model, **params):
        with open(call_log, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        parts = []
        for path, content in returned:
            parts.append("-----BEGIN FILE " + nonce + ": " + path + "-----\n")
            parts.append(content)
            parts.append("-----END FILE " + nonce + "-----\n")
        parts.append("-----END REPLY " + nonce + "-----\n")
        return {
            "text": "".join(parts),
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    bundle = FakeSpecBundle(
        component_id="comp-foo-bar",
        spec_bundle_hash="sha256:" + "a1" * 32,
        spec="# Foo Bar\n\nThe foo-bar component.",
        interface="# Library\n\nfoo() -> None",
        constraints="",
        glossary="",
        hint_code=None,
    )

    result = generator.generate(
        bundle,
        "anthropic:claude-sonnet-5",
        None,
        repo_root=repo_root,
        llm_backend=mock_backend,
    )

    assert call_log.exists(), "mock model was never called"
    assert field(result, "model_call_error") is None, field(result, "model_call_error")
    assert field(result, "refused") is None, field(result, "refused")

    out = repo_root / "gen" / "foo-bar"
    assert (out / "foo_bar.py").is_file()
    assert (out / "helpers" / "__init__.py").is_file()
    assert (out / "foo_bar_extra.py").is_file()

    assert (out / "foo_bar.py").read_text(encoding="utf-8") == "X = 1\n"
    assert (out / "helpers" / "__init__.py").read_text(encoding="utf-8") == "Y = 2\n"
    assert (out / "foo_bar_extra.py").read_text(encoding="utf-8") == "Z = 3\n"

    assert not (out / "foo-bar").exists()
    assert not (out / "gen").exists()