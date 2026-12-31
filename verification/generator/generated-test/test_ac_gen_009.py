# hotdocs-criterion: sha256:27c26231891c66f7b023f4fbab2e88b0fd439317a303ffa1f63e0ae51c3290da
"""AC-GEN-009: a sealed component, or one with a pinned .overrides.json, is
refused before any model call: the mock model is never called, files is
empty, model_call_error is null, and refused names the exemption."""

import json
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class Bundle(dict):
    """A SpecBundle stand-in readable both as a mapping and by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def make_bundle(component_id, hash_char):
    return Bundle(
        component_id=component_id,
        spec_bundle_hash="sha256:" + hash_char * 64,
        spec="# Spec\n\nSome requirement text.",
        interface="# Library\n\n```\nVALUE: int\n```",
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


def write_component_md(repo_root, slug, sealed_lines):
    comp_dir = repo_root / "specs" / "components" / slug
    comp_dir.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.replace("-", " ").title() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        + sealed_lines
        + "---\n"
        "\n"
        "# " + slug.replace("-", " ").title() + "\n"
    )
    (comp_dir / "component.md").write_text(text, encoding="utf-8")


def plant_python_adapter(repo_root):
    adapter_dir = repo_root / "gen" / "kind-python"
    adapter_dir.mkdir(parents=True, exist_ok=True)
    (adapter_dir / "kind_python.py").write_text(PYTHON_ADAPTER, encoding="utf-8")


def make_mock(log_path):
    def mock_backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "text": "",
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return mock_backend


@pytest.mark.parametrize(
    "case, expected_reason",
    [("sealed", "sealed-component"), ("pinned", "pinned-override")],
)
def test_ac_gen_009_refused_before_any_model_call(tmp_path, monkeypatch, case, expected_reason):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_python_adapter(repo_root)

    if case == "sealed":
        slug = "sealed-thing"
        write_component_md(
            repo_root, slug, "sealed: true\nsource_path: legacy/foo/\n"
        )
        bundle = make_bundle("comp-" + slug, "a")
    else:
        slug = "pinned-thing"
        write_component_md(repo_root, slug, "sealed: false\n")
        gen_dir = repo_root / "gen" / slug
        gen_dir.mkdir(parents=True, exist_ok=True)
        (gen_dir / ".overrides.json").write_text(
            json.dumps(["foo.py"]), encoding="utf-8"
        )
        bundle = make_bundle("comp-" + slug, "b")

    log_path = tmp_path / "mock_calls.log"
    mock_backend = make_mock(log_path)

    result = generator.generate(
        bundle, "mock-model", None, repo_root=repo_root, llm_backend=mock_backend
    )

    # The mock model is never called.
    assert not log_path.exists() or log_path.read_text(encoding="utf-8") == ""

    assert field(result, "files") == {}
    assert field(result, "model_call_error") is None
    refused = field(result, "refused")
    assert isinstance(refused, str)
    assert refused == expected_reason