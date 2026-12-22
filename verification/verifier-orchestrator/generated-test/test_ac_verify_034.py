# hotdocs-criterion: sha256:c065beaf867a19d30c4d6ba3c3a661f867fc0aa00ba8fcfedbfaf32bec0eb543
import importlib.util
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FENCE = "`" * 3


def library_text(bare_line):
    return (
        FENCE + "\n"
        + bare_line + "\n"
        + FENCE + "\n"
        + "\n"
        + FENCE + "python\n"
        + "class Helper:\n"
        + "    def __init__(self, name):\n"
        + "        pass\n"
        + "build(x)\n"
        + FENCE + "\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source(log_path):
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        "        fh.write(criterion_id + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': 'Given x When y Then z',\n"
        "        'requirement_text': 'R-FOO-001 text',\n"
        "        'interface': 'run(a, b)',\n"
        "        'glossary': 'Glossary.',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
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
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Foo** — a fixture term.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Foo runs things.\n",
    )
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Runs things.\n",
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
        + FENCE + "gherkin\n"
        "Given the component's interface\n"
        "When a reader reads it\n"
        "Then it is clear\n"
        + FENCE + "\n",
    )
    write(comp / "interface" / "library.md", library_text("run(a, b)"))
    write(repo_root / "gen" / "foo" / "foo.py", "def run(a, b):\n    return a\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(repo_root / "assembler.log"),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def test_interface_drift_uses_only_bare_blocks(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []

    write(
        repo_root / "specs" / "components" / "foo" / "interface" / "library.md",
        library_text("run(a, b, c)"),
    )

    report2 = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report2, "interface_drift") is True
    assert len(list(field(report2, "interface_drift_findings"))) >= 1
    assert field(report2, "overall") == "fail"