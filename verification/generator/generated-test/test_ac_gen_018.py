# hotdocs-criterion: sha256:91f880139a11a244d454e09391c91e01cb13814f5490a77592ef85094f28a967
import re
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


def _plant_repo(repo_root):
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    comp = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")


def _make_bundle(spec_bundle_hash):
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": spec_bundle_hash,
        "spec": "# Widget Maker\n\nMakes widgets.",
        "interface": "make_widget() -> str",
        "constraints": "None.",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {},
    }


def _mock_backend(prompt, model, **params):
    nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
    text = (
        "Here is the code.\n"
        + "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
        + "def make_widget():\n"
        + "    return " + repr("widget") + "\n"
        + "-----END FILE " + nonce + "-----\n"
        + "-----END REPLY " + nonce + "-----\n"
    )
    return {
        "text": text,
        "model": model,
        "backend": "mock",
        "model_call_error": None,
    }


@pytest.mark.parametrize(
    "spec_bundle_hash",
    [
        "sha256:" + "a1" * 32,
        "sha256:" + "0123456789abcdef" * 4,
    ],
)
def test_ac_gen_018_result_hash_equals_bundle_hash(tmp_path, monkeypatch, spec_bundle_hash):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant_repo(repo_root)

    bundle = _make_bundle(spec_bundle_hash)

    result = generator.generate(
        bundle,
        "mock-model",
        None,
        repo_root=repo_root,
        llm_backend=_mock_backend,
    )

    assert field(result, "model_call_error") is None, field(result, "model_call_error")
    assert field(result, "refused") is None, field(result, "refused")
    assert field(result, "files"), "expected the mock's files in the result"
    assert field(result, "spec_bundle_hash") == spec_bundle_hash
    assert field(result, "spec_bundle_hash") == bundle["spec_bundle_hash"]