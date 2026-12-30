# hotdocs-criterion: sha256:9fa1d3d38eb4d9e646c05d17e819ac7c4cffc3dc35129864d9e564964a198206
"""AC-GEN-002: in hint mode, hint_code reaches the model as its own labeled
section, separate from the cold bundle fields (R-GEN-002)."""

import re
from pathlib import Path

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

COLD_HEADINGS = [
    "## SPEC",
    "## INTERFACE",
    "## CONSTRAINTS",
    "## DEPENDENCY INTERFACES",
    "## DEPENDENCY CONTEXT",
    "## VARS",
    "## GLOSSARY",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def section(prompt, heading):
    lines = prompt.split("\n")
    start = lines.index(heading) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end]).rstrip("\n")


class Bundle:
    """An object with the SpecBundle fields that also reads as a mapping."""

    _FIELDS = (
        "component_id",
        "spec_bundle_hash",
        "spec",
        "interface",
        "constraints",
        "dependency_interfaces",
        "dependency_context",
        "dependency_usage",
        "vars",
        "glossary",
        "hint_code",
        "spec_bundle_parts",
        "indirect_code",
        "testing_hash",
    )

    def __init__(self, **kwargs):
        for name in self._FIELDS:
            setattr(self, name, kwargs[name])

    def __getitem__(self, key):
        if key not in self._FIELDS:
            raise KeyError(key)
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key) if key in self._FIELDS else default

    def keys(self):
        return list(self._FIELDS)

    def __iter__(self):
        return iter(self._FIELDS)

    def __len__(self):
        return len(self._FIELDS)

    def __contains__(self, key):
        return key in self._FIELDS


def _plant_repo(repo_root):
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(PYTHON_ADAPTER_SOURCE, encoding="utf-8")
    component = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    component.parent.mkdir(parents=True, exist_ok=True)
    component.write_text(COMPONENT_MD, encoding="utf-8")


def test_ac_gen_002_hint_code_is_its_own_labeled_section(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant_repo(repo_root)

    hint_main = "HINT_SENTINEL_MAIN = 4242\n"
    hint_util = "def hint_sentinel_helper():\n    return 'hintutilmarker'\n"
    hint_code = {
        "widget_maker.py": hint_main,
        "util/helpers.py": hint_util,
    }

    bundle = Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + "a" * 64,
        spec="COLDSPECMARKER widget maker makes widgets.",
        interface="COLDINTERFACEMARKER make_widget() -> int",
        constraints="COLDCONSTRAINTSMARKER no network.",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="COLDGLOSSARYMARKER widget: a thing.",
        hint_code=hint_code,
        spec_bundle_parts={},
        indirect_code={},
        testing_hash="",
    )

    recorded = []

    def mock_backend(prompt, model, **params):
        recorded.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "VALUE = 1\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    result = generator.generate(
        bundle, "mock-model", repo_root=repo_root, llm_backend=mock_backend
    )

    assert field(result, "refused") is None
    assert field(result, "cache_hit") is False
    assert len(recorded) >= 1
    prompt = recorded[0]
    lines = prompt.split("\n")

    # hint_code appears under its own heading.
    assert "## HINT_CODE" in lines
    hint_section = section(prompt, "## HINT_CODE")

    assert "--- hint file: widget_maker.py ---" in hint_section
    assert "--- end hint file: widget_maker.py ---" in hint_section
    assert "--- hint file: util/helpers.py ---" in hint_section
    assert "--- end hint file: util/helpers.py ---" in hint_section
    assert "HINT_SENTINEL_MAIN = 4242" in hint_section
    assert "hintutilmarker" in hint_section

    # Files are sorted by path: util/helpers.py before widget_maker.py.
    assert hint_section.index("--- hint file: util/helpers.py ---") < hint_section.index(
        "--- hint file: widget_maker.py ---"
    )

    # Distinct from the cold bundle fields: each cold section exists, carries
    # its own content, and none carries the hint code.
    cold_markers = {
        "## SPEC": "COLDSPECMARKER",
        "## INTERFACE": "COLDINTERFACEMARKER",
        "## CONSTRAINTS": "COLDCONSTRAINTSMARKER",
        "## GLOSSARY": "COLDGLOSSARYMARKER",
    }
    for heading in COLD_HEADINGS:
        assert heading in lines, heading
        text = section(prompt, heading)
        assert "HINT_SENTINEL_MAIN" not in text, heading
        assert "hintutilmarker" not in text, heading
        assert "--- hint file:" not in text, heading
    for heading, marker in cold_markers.items():
        assert marker in section(prompt, heading), heading
        assert marker not in hint_section, heading

    # The hint section comes after the cold bundle sections.
    hint_index = lines.index("## HINT_CODE")
    for heading in COLD_HEADINGS:
        assert lines.index(heading) < hint_index, heading

    # Hint content appears only within the HINT_CODE section.
    assert prompt.count("HINT_SENTINEL_MAIN = 4242") == 1
    assert prompt.count("hintutilmarker") == 1