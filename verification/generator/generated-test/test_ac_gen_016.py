# hotdocs-criterion: sha256:cace914ed1091dded04936f111bae70387a55393237d8591ab9558bb69406920
import hashlib
import re
import uuid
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


class Bundle(dict):
    """A SpecBundle stand-in readable both as a mapping and by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    comp_dir = repo_root / "specs" / "components" / "widget-maker"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(COMPONENT_MD, encoding="utf-8")
    adapter_dir = repo_root / "gen" / "kind-python"
    adapter_dir.mkdir(parents=True)
    (adapter_dir / "kind_python.py").write_text(PYTHON_ADAPTER, encoding="utf-8")
    return repo_root


def _cold_bundle():
    digest = hashlib.sha256(uuid.uuid4().hex.encode("utf-8")).hexdigest()
    return Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + digest,
        spec="# Widget Maker\n\nMakes widgets.",
        interface="# Library\n\nmake() -> int",
        constraints="No network access.",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="- **Widget** - a thing that is made.",
        hint_code=None,
        spec_bundle_parts={},
    )


def test_ac_gen_016_prompt_instructs_flat_module_or_package_layout(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = _make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)

    bundle = _cold_bundle()
    assert bundle.hint_code is None  # cold mode

    recorded = []

    def mock_backend(prompt, model, **params):
        recorded.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        text = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "def make():\n"
            "    return 1\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    result = generator.generate(
        bundle,
        "claude-sonnet-5",
        repo_root=repo_root,
        llm_backend=mock_backend,
    )

    assert len(recorded) == 1, "the mock model should have been called exactly once"
    prompt = recorded[0]

    # The layout instruction is part of the fixed instructions, which precede
    # every bundle-derived section.
    assert "## SPEC" in prompt.split("\n")
    fixed = prompt[: prompt.index("\n## SPEC\n")] if "\n## SPEC\n" in prompt else prompt
    lower = fixed.lower()

    # Names the real flat module and the package alternative.
    assert "widget_maker.py" in fixed
    assert "widget_maker/" in fixed
    assert "__init__.py" in fixed

    # Directly under gen/<component>/.
    assert ("gen/widget-maker" in fixed) or ("gen/<component>" in fixed)

    # Never a deeper src/-style layout.
    assert "src" in lower

    # The bundle's own text never mentions these, so they come from the
    # instructions, not from echoed bundle content.
    for text in (bundle.spec, bundle.interface, bundle.constraints, bundle.glossary):
        assert "widget_maker" not in text
        assert "src" not in text.lower()

    # Sanity: the call produced the candidate.
    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    assert "widget_maker.py" in field(result, "files")