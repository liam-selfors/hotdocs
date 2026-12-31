# hotdocs-criterion: sha256:4ad19a163107d24e8e39e65f8e142a09b39f3aad7d2ff32d11450632b7d14d95
"""AC-GEN-018 (R-GEN-017): GenerationResult.spec_bundle_hash equals the
bundle's own spec_bundle_hash exactly."""

import re
from dataclasses import dataclass, field as dc_field
from pathlib import Path

import pytest

import generator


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


@dataclass
class Bundle:
    component_id: str
    spec_bundle_hash: str
    spec: str = ""
    interface: str = ""
    constraints: str = ""
    dependency_interfaces: dict = dc_field(default_factory=dict)
    dependency_context: dict = dc_field(default_factory=dict)
    dependency_usage: dict = dc_field(default_factory=dict)
    vars: dict = dc_field(default_factory=dict)
    glossary: str = ""
    hint_code: object = None
    spec_bundle_parts: dict = dc_field(default_factory=dict)
    indirect_code: dict = dc_field(default_factory=dict)
    testing_hash: str = ""

    def __getitem__(self, key):
        try:
            return getattr(self, key)
        except AttributeError:
            raise KeyError(key)

    def get(self, key, default=None):
        return getattr(self, key, default)

    def keys(self):
        return list(self.__dataclass_fields__.keys())

    def __contains__(self, key):
        return key in self.__dataclass_fields__


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _plant_repo(repo_root):
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(PYTHON_ADAPTER_SOURCE, encoding="utf-8")
    comp = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")


def _make_mock(log_path):
    def mock_backend(prompt, model, **params):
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

    return mock_backend


@pytest.mark.parametrize("digit", ["a", "b"])
def test_result_spec_bundle_hash_equals_bundle_hash(tmp_path, monkeypatch, digit):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant_repo(repo_root)

    log_path = tmp_path / "mock_calls.log"
    known_hash = "sha256:" + digit * 64
    bundle = Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash=known_hash,
        spec="# Widget Maker\n\nProvides VALUE.",
        interface="VALUE: int",
        constraints="None.",
        spec_bundle_parts={"spec": "sha256:" + "d" * 64, "dependency_code": "sha256:" + "e" * 64},
    )

    result = generator.generate(
        bundle,
        "mock-model",
        repo_root=repo_root,
        llm_backend=_make_mock(log_path),
    )

    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    assert field(result, "files")
    assert log_path.exists() and log_path.read_text(encoding="utf-8").count("call\n") >= 1

    assert field(result, "spec_bundle_hash") == known_hash
    assert field(result, "spec_bundle_hash") == bundle.spec_bundle_hash