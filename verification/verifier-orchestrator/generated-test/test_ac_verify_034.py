# hotdocs-criterion: sha256:e6136940f071639452dc58c48a06e31ffedbe4b4d0dcf61f57f85f99f51baee9
"""AC-VERIFY-034: a bare fenced block documents callables; a language-tagged
block is an example and never documentation (R-VERIFY-004, D387)."""

from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def library_text(bare_line):
    return (
        "# Library\n"
        "\n"
        "```\n"
        + bare_line + "\n"
        "```\n"
        "\n"
        "```python\n"
        "class Helper:\n"
        "    def __init__(self, name):\n"
        "        pass\n"
        "build(x)\n"
        "```\n"
    )


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': 'Given foo When run Then a',\n"
        "        'requirement_text': 'run returns a',\n"
        "        'interface': 'run(a, b)',\n"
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
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns its first argument.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "A user can run foo.\n",
    )
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Foo** — a fixture.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** — `run(a, b)` MUST return `a`.\n",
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
        "When its requirement is read\n"
        "Then it is clear\n"
        "```\n",
    )
    write(comp / "interface" / "library.md", library_text("run(a, b)"))
    write(repo_root / "gen" / "foo" / "foo.py", "def run(a, b):\n    return a\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )


def judge(bundle):
    return {"result": "pass", "rationale": "clear"}


def test_bare_block_documents_and_python_block_does_not(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify(
        "comp-foo", repo_root, judge=judge, mutate=False
    )
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []

    write(
        repo_root / "specs" / "components" / "foo" / "interface" / "library.md",
        library_text("run(a, b, c)"),
    )

    report = verifier_orchestrator.verify(
        "comp-foo", repo_root, judge=judge, mutate=False
    )
    assert field(report, "interface_drift") is True
    assert list(field(report, "interface_drift_findings")) == [
        "run(a, b, c) is documented, but gen/foo/foo.py defines run(a, b)"
    ]
    assert field(report, "overall") == "fail"