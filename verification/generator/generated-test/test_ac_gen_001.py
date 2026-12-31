# hotdocs-criterion: sha256:322a3a2c0c2dac38d07a2ce931eab1e82007558885b722985e27bc7b5ad98808
import re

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


def test_ac_gen_001_cold_prompt_sections(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    adapter_dir = repo_root / "gen" / "kind-python"
    adapter_dir.mkdir(parents=True)
    (adapter_dir / "kind_python.py").write_text(PYTHON_ADAPTER, encoding="utf-8")

    bundle = Bundle(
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
        indirect_code={},
        testing_hash="",
    )

    recorded = []

    def mock_backend(prompt, model, **params):
        recorded.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": foo.py-----\n"
            + "VALUE = 1\n"
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    result = generator.generate(
        bundle, "claude-sonnet-5", repo_root=repo_root, llm_backend=mock_backend
    )

    assert len(recorded) == 1, (recorded, field(result, "model_call_error"), field(result, "refused"))
    prompt = recorded[0]

    assert section(prompt, "## SPEC") == "SPEC-MARK"
    assert section(prompt, "## DEPENDENCY CONTEXT") == "### comp-bar\nDC-MARK"

    own_sections = {
        "## INTERFACE": "IFACE-MARK",
        "## CONSTRAINTS": "CONS-MARK",
        "## DEPENDENCY INTERFACES": "DI-MARK",
        "## VARS": "VAR-MARK",
        "## GLOSSARY": "GLOSS-MARK",
    }
    all_headings = list(own_sections) + ["## SPEC", "## DEPENDENCY CONTEXT"]
    for heading, marker in own_sections.items():
        assert marker in section(prompt, heading), (heading, marker)
        for other in all_headings:
            if other != heading:
                assert marker not in section(prompt, other), (other, marker)
    assert "### comp-bar" in section(prompt, "## DEPENDENCY INTERFACES")
    assert "### VAR-X" in section(prompt, "## VARS")

    lines = prompt.split("\n")
    assert "## DEPENDENCY USAGE" not in lines
    assert "## HINT_CODE" not in lines
    assert "## RETRY_FEEDBACK" not in lines