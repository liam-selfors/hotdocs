# hotdocs-criterion: sha256:6947d87366ec6f7a8b3308502f6737e4d9bf0b062144a3b18de425f8950182d0
"""AC-VERIFY-034: interface drift reads only bare fenced blocks (R-VERIFY-004)."""

from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BARE_LINE = "run(a, b)"

LIBRARY_TEMPLATE_HEAD = "# Library\n\n```\n"
LIBRARY_TEMPLATE_TAIL = (
    "\n```\n"
    "\n"
    "```python\n"
    "class Helper:\n"
    "    def __init__(self, name):\n"
    "        pass\n"
    "build(x)\n"
    "```\n"
)


def library_text(bare_line):
    return LIBRARY_TEMPLATE_HEAD + bare_line + LIBRARY_TEMPLATE_TAIL


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr("R-FOO-001") + ",\n"
        "        'criterion_text': " + repr("Given x\nWhen y\nThen z") + ",\n"
        "        'requirement_text': " + repr("run MUST return a.") + ",\n"
        "        'interface': " + repr("run(a, b)") + ",\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "---\n"
        "\n"
        "# Foo capability\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** \u2014 `run` MUST return `a`.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the foo component\n"
        "When its interface is read\n"
        "Then it is clear\n"
        "```\n",
    )
    write(comp / "interface" / "library.md", library_text(BARE_LINE))
    write(repo_root / "gen" / "foo" / "foo.py", "def run(a, b):\n    return a\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )


def judge(bundle):
    return {"result": "pass", "rationale": "clear"}


def test_bare_block_documents_and_language_block_does_not(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []

    write(
        repo_root / "specs" / "components" / "foo" / "interface" / "library.md",
        library_text("run(a, b, c)"),
    )

    report2 = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)
    assert field(report2, "interface_drift") is True
    assert list(field(report2, "interface_drift_findings")) == [
        "run(a, b, c) is documented, but gen/foo/foo.py defines run(a, b)"
    ]
    assert field(report2, "overall") == "fail"