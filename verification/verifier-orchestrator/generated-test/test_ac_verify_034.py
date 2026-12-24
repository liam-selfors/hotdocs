# hotdocs-criterion: sha256:3da8a500fd526eeb0fef84aec2605f22b98de65c304346054846e315d603a6fa
"""AC-VERIFY-034: interface drift reads only bare fenced blocks (R-VERIFY-004)."""

from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FOO_SOURCE = "def run(a, b):\n    return a\n"

LIBRARY_PREFIX = "# Library\n\n"
LIBRARY_SUFFIX = (
    "\n"
    "Example:\n"
    "\n"
    "```python\n"
    "class Helper:\n"
    "    def __init__(self, name):\n"
    "        pass\n"
    "build(x)\n"
    "```\n"
)


def library_text(documented_line):
    return LIBRARY_PREFIX + "```\n" + documented_line + "\n```\n" + LIBRARY_SUFFIX


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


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


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def build_fixture(repo_root):
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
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
        "A fixture component whose run returns its first argument.\n",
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
        "# P-FOO\n"
        "\n"
        "Foo runs things.\n",
    )
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Foo** - a fixture.\n",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** - `run` MUST return its first argument.\n",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the foo component\n"
        "When its specification is read\n"
        "Then run is described clearly\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "interface" / "library.md",
        library_text("run(a, b)"),
    )
    write(repo_root / "gen" / "foo" / "foo.py", FOO_SOURCE)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def test_bare_block_documents_and_python_block_is_example(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    assert (repo_root / "gen" / "foo" / "foo.py").read_text(encoding="utf-8") == FOO_SOURCE

    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []

    write(
        repo_root / "specs" / "components" / "foo" / "interface" / "library.md",
        library_text("run(a, b, c)"),
    )

    report2 = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report2, "interface_drift") is True
    assert field(report2, "overall") == "fail"
    assert list(field(report2, "interface_drift_findings")) == [
        "run(a, b, c) is documented, but gen/foo/foo.py defines run(a, b)"
    ]