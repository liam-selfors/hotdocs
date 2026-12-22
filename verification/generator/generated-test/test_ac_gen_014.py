# hotdocs-criterion: sha256:814f09601011235271916daafc6a9cea66e9258e145d096a91a96ec1ce065553
"""AC-GEN-014: dependency_usage reaches the model as its own labeled section,
separate from dependency_interfaces (R-GEN-013)."""

import re
from pathlib import Path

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
    "depends_on: [comp-bar]\n"
    "sealed: false\n"
    "---\n"
    "\n"
    "# Widget Maker\n"
)

INTERFACE_MARKER = "BARIFACEMARKER7731"
USAGE_MARKER = "BARUSAGEMARKER4419"

DEP_INTERFACE_TEXT = (
    "# Library\n"
    "\n"
    "bar_get(key: str) -> Entry\n"
    "\n"
    + INTERFACE_MARKER
)

DEP_USAGE_TEXT = (
    "Module: bar_lib (import bar_lib)\n"
    "\n"
    "def bar_get(key: str) -> dict:\n"
    "    \"\"\"" + USAGE_MARKER + " Return the entry stored under key.\"\"\""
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


def section(prompt, heading):
    lines = prompt.split("\n")
    start = lines.index(heading) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end]).rstrip("\n")


def _make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    comp = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    comp.parent.mkdir(parents=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")
    return repo_root


def _bundle():
    return Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + "ab" * 32,
        spec="# Widget Maker\n\nMakes widgets.",
        interface="# Library\n\nmake_widget() -> str",
        constraints="No network.",
        dependency_interfaces={"comp-bar": DEP_INTERFACE_TEXT},
        dependency_context={"comp-bar": "Bar stores entries."},
        dependency_usage={"comp-bar": DEP_USAGE_TEXT},
        vars={},
        glossary="Glossary text.",
        hint_code=None,
        spec_bundle_parts={"spec": "sha256:" + "cd" * 32, "dependency_code": "sha256:" + "ef" * 32},
    )


def test_ac_gen_014_dependency_usage_is_its_own_section(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = _make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)

    calls = []

    def mock_backend(prompt, model, **params):
        calls.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        text = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "def make_widget():\n"
            "    return \"widget\"\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    bundle = _bundle()
    result = generator.generate(
        bundle, "mock-model", repo_root=repo_root, llm_backend=mock_backend
    )

    assert field(result, "refused") is None
    assert len(calls) >= 1, "the mock model was never called"
    prompt = calls[0]
    lines = prompt.split("\n")

    # Both sections are present, each under its own heading.
    assert "## DEPENDENCY USAGE" in lines
    assert "## DEPENDENCY INTERFACES" in lines
    assert lines.index("## DEPENDENCY USAGE") != lines.index("## DEPENDENCY INTERFACES")

    usage = section(prompt, "## DEPENDENCY USAGE")
    interfaces = section(prompt, "## DEPENDENCY INTERFACES")

    # The usage section carries the dependency's usage text, keyed by dependency.
    assert "### comp-bar" in usage.split("\n")
    assert DEP_USAGE_TEXT.strip() in usage
    assert USAGE_MARKER in usage

    # The interfaces section carries the interface text.
    assert "### comp-bar" in interfaces.split("\n")
    assert INTERFACE_MARKER in interfaces

    # Never merged: neither section holds the other's content.
    assert USAGE_MARKER not in interfaces
    assert INTERFACE_MARKER not in usage