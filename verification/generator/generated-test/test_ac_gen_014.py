# hotdocs-criterion: sha256:c577336a93b188728c617325c07277f0256f3ac7e2d6c4b2ea06aea8cdf0ed8a
"""AC-GEN-014: dependency_usage reaches the model as its own labeled section,
separate from dependency_interfaces (R-GEN-013)."""

import re
from pathlib import Path

import generator


FAKE_PYTHON_ADAPTER = (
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

USAGE_TEXT = (
    "Module: widget_store (import widget_store)\n"
    "\n"
    "def fetch_widget(widget_id: str, *, fresh: bool = False) -> dict\n"
    "    Return the stored widget record for widget_id."
)

INTERFACE_TEXT = (
    "# Library\n"
    "\n"
    "INTERFACE-ONLY-MARKER: fetch_widget(widget_id) -> Widget"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def section(prompt, heading):
    lines = prompt.split("\n")
    start = lines.index(heading) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end]).rstrip("\n")


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "spec": "# Widget Maker\n\nMakes widgets.",
        "interface": "# Library\n\nmake_widget() -> dict",
        "constraints": "# Constraints\n\nNone.",
        "dependency_interfaces": {"comp-widget-store": INTERFACE_TEXT},
        "dependency_context": {"comp-widget-store": "Stores widgets."},
        "dependency_usage": {"comp-widget-store": USAGE_TEXT},
        "vars": {},
        "glossary": "# Glossary\n\nNothing.",
        "hint_code": None,
        "spec_bundle_parts": {},
        "indirect_code": {},
        "testing_hash": "",
    }


def test_dependency_usage_is_its_own_section(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(FAKE_PYTHON_ADAPTER, encoding="utf-8")

    log_path = tmp_path / "prompts.log"
    recorded = []

    def mock_backend(prompt, model, **params):
        recorded.append(prompt)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "VALUE = 1\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    result = generator.generate(
        make_bundle(),
        "anthropic:claude-sonnet-5",
        repo_root=repo_root,
        llm_backend=mock_backend,
    )

    assert field(result, "refused") is None
    assert len(recorded) == 1
    assert log_path.read_text(encoding="utf-8").splitlines() == ["called"]
    prompt = recorded[0]
    lines = prompt.split("\n")

    # Both sections exist, each under its own heading.
    assert "## DEPENDENCY USAGE" in lines
    assert "## DEPENDENCY INTERFACES" in lines
    assert lines.index("## DEPENDENCY USAGE") != lines.index("## DEPENDENCY INTERFACES")

    usage = section(prompt, "## DEPENDENCY USAGE")
    interfaces = section(prompt, "## DEPENDENCY INTERFACES")

    # The usage section carries the dependency's usage entry as a mapping.
    assert "### comp-widget-store" in usage.split("\n")
    assert USAGE_TEXT in usage
    assert "INTERFACE-ONLY-MARKER" not in usage

    # The interfaces section carries only the interface, never the usage.
    assert "### comp-widget-store" in interfaces.split("\n")
    assert "INTERFACE-ONLY-MARKER" in interfaces
    assert USAGE_TEXT not in interfaces
    assert "def fetch_widget(widget_id: str, *, fresh: bool = False) -> dict" not in interfaces