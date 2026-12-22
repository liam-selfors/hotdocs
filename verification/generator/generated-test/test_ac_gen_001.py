# hotdocs-criterion: sha256:5bcf8c4991390c5fc98efb3c40b4494b4675bdbeebecf32802f5479c28df5aa9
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


class Bundle(dict):
    """A mapping with the SpecBundle fields that also reads by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def section(prompt, heading):
    lines = prompt.split("\n")
    start = lines.index(heading) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end]).rstrip("\n")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_bundle():
    return Bundle(
        component_id="comp-foo",
        spec_bundle_hash="sha256:" + "a" * 64,
        spec="SPEC-MARK",
        interface="IFACE-MARK",
        constraints="CONS-MARK",
        dependency_interfaces={"comp-bar": "DI-MARK"},
        dependency_context={"comp-bar": "DC-MARK"},
        dependency_usage={"comp-bar": ""},
        vars={"VAR-X": "VAR-MARK"},
        glossary="GLOSS-MARK",
        hint_code=None,
        spec_bundle_parts={},
    )


def test_ac_gen_001_cold_prompt_sections(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.chdir(tmp_path)
    repo_root = tmp_path

    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")

    recorded = []

    def mock_backend(prompt, model, **params):
        recorded.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        text = (
            "-----BEGIN FILE " + nonce + ": foo.py-----\n"
            "x = 1\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    generator.generate(
        make_bundle(),
        "mock-model",
        repo_root=repo_root,
        llm_backend=mock_backend,
    )

    assert len(recorded) >= 1, "the mock model was never called"
    prompt = recorded[0]
    lines = prompt.split("\n")

    assert section(prompt, "## SPEC") == "SPEC-MARK"
    assert section(prompt, "## DEPENDENCY CONTEXT") == "### comp-bar\nDC-MARK"

    own_sections = {
        "## INTERFACE": "IFACE-MARK",
        "## CONSTRAINTS": "CONS-MARK",
        "## DEPENDENCY INTERFACES": "DI-MARK",
        "## VARS": "VAR-MARK",
        "## GLOSSARY": "GLOSS-MARK",
    }
    all_headings = ["## SPEC", "## DEPENDENCY CONTEXT"] + list(own_sections)
    for heading, marker in own_sections.items():
        assert heading in lines, heading + " missing from prompt"
        assert marker in section(prompt, heading), marker + " not in " + heading
        for other in all_headings:
            if other != heading:
                assert marker not in section(prompt, other), marker + " also in " + other

    assert "### comp-bar" in section(prompt, "## DEPENDENCY INTERFACES")
    assert "### VAR-X" in section(prompt, "## VARS")

    assert "## DEPENDENCY USAGE" not in lines
    assert "## HINT_CODE" not in lines
    assert "## RETRY_FEEDBACK" not in lines