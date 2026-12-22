# hotdocs-criterion: sha256:d2cfd3ba68ccbb30e491751ca57e4afb29329218e0f3c062322dc6a416178434
"""AC-GEN-002: in hint mode, hint_code reaches the model in its own,
distinctly labeled section, separate from the cold bundle fields."""

import collections.abc
import dataclasses
import hashlib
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
    "depends_on: []\n"
    "sealed: false\n"
    "---\n"
    "\n"
    "# Widget Maker\n"
)


@dataclasses.dataclass
class FakeSpecBundle(collections.abc.Mapping):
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
    hint_code: dict = None
    spec_bundle_parts: dict = dataclasses.field(default_factory=dict)

    def _names(self):
        return [f.name for f in dataclasses.fields(self)]

    def __getitem__(self, key):
        if key not in self._names():
            raise KeyError(key)
        return getattr(self, key)

    def __iter__(self):
        return iter(self._names())

    def __len__(self):
        return len(self._names())


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def section(prompt, heading):
    lines = prompt.split("\n")
    start = lines.index(heading) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end]).rstrip("\n")


COLD_HEADINGS = [
    "## SPEC",
    "## INTERFACE",
    "## CONSTRAINTS",
    "## DEPENDENCY INTERFACES",
    "## DEPENDENCY CONTEXT",
    "## VARS",
    "## GLOSSARY",
]


def test_ac_gen_002_hint_code_is_its_own_labeled_section(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    repo_root = tmp_path / "repo"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    component_md = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    component_md.parent.mkdir(parents=True)
    component_md.write_text(COMPONENT_MD, encoding="utf-8")

    log_dir = tmp_path / "log"
    log_dir.mkdir()

    hint_code = {
        "widget_maker.py": "HINT_MARKER_MAIN = 4242\n",
        "helper.py": "HINT_MARKER_HELPER = 1717\n",
    }
    bundle = FakeSpecBundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + hashlib.sha256(b"ac-gen-002 bundle").hexdigest(),
        spec="COLD_SPEC_TEXT widget maker makes widgets.",
        interface="COLD_INTERFACE_TEXT make_widget() -> str",
        constraints="COLD_CONSTRAINTS_TEXT be quick.",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="COLD_GLOSSARY_TEXT widget means a thing.",
        hint_code=hint_code,
        spec_bundle_parts={},
    )

    calls = []

    def mock_backend(prompt, model, **params):
        calls.append(prompt)
        n = len(list(log_dir.iterdir()))
        (log_dir / ("prompt_" + str(n) + ".txt")).write_text(prompt, encoding="utf-8")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "def make_widget():\n"
            "    return \"widget\"\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    result = generator.generate(
        bundle, "claude-sonnet-5", repo_root=repo_root, llm_backend=mock_backend
    )
    assert result is not None
    assert field(result, "refused") is None

    recorded = sorted(log_dir.iterdir())
    assert len(recorded) >= 1, "mock model was never called"
    prompt = recorded[0].read_text(encoding="utf-8")

    lines = prompt.split("\n")
    assert "## HINT_CODE" in lines, "no distinct HINT_CODE section heading"
    hint_section = section(prompt, "## HINT_CODE")

    # Each hint file appears inside the HINT_CODE section, labeled.
    for path, content in hint_code.items():
        begin = "--- hint file: " + path + " ---"
        end = "--- end hint file: " + path + " ---"
        assert begin in hint_section
        assert end in hint_section
        body = content.rstrip("\n")
        b = hint_section.index(begin)
        c = hint_section.index(body, b)
        e = hint_section.index(end, c)
        assert b < c < e

    # Files sorted by path.
    assert hint_section.index("--- hint file: helper.py ---") < hint_section.index(
        "--- hint file: widget_maker.py ---"
    )

    # The cold sections are present, separate, and free of hint code.
    for heading in COLD_HEADINGS:
        assert heading in lines, heading
        text = section(prompt, heading)
        assert "HINT_MARKER_MAIN" not in text
        assert "HINT_MARKER_HELPER" not in text
        assert "--- hint file:" not in text
        assert lines.index(heading) < lines.index("## HINT_CODE")

    assert "COLD_SPEC_TEXT" in section(prompt, "## SPEC")
    assert "COLD_INTERFACE_TEXT" in section(prompt, "## INTERFACE")
    assert "COLD_CONSTRAINTS_TEXT" in section(prompt, "## CONSTRAINTS")
    assert "COLD_GLOSSARY_TEXT" in section(prompt, "## GLOSSARY")

    # The HINT_CODE section holds none of the cold bundle fields.
    for cold in ("COLD_SPEC_TEXT", "COLD_INTERFACE_TEXT", "COLD_CONSTRAINTS_TEXT", "COLD_GLOSSARY_TEXT"):
        assert cold not in hint_section

    # Hint code appears nowhere outside its own section.
    for marker in ("HINT_MARKER_MAIN", "HINT_MARKER_HELPER"):
        assert prompt.count(marker) == hint_section.count(marker)