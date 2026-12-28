# hotdocs-criterion: sha256:d1b95e51d3c1daf816a0db24adef36110b484b6337246b442b91c96934ca8038
import importlib.util
import sys
from pathlib import Path

import verifier_orchestrator


FOO_SOURCE = "def run(a, b):\n    return a\n"

FENCE = "```"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def library_text(bare_line):
    return (
        "# Library\n"
        "\n"
        + FENCE + "\n"
        + bare_line + "\n"
        + FENCE + "\n"
        "\n"
        + FENCE + "python\n"
        "class Helper:\n"
        "    def __init__(self, name):\n"
        "        pass\n"
        "build(x)\n"
        + FENCE + "\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [foo-team]\n"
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
        "Given the foo component\n"
        "When its specification is read\n"
        "Then run is clearly described\n"
        + FENCE + "\n",
    )
    write(comp / "interface" / "library.md", library_text("run(a, b)"))
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [foo-team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "A capability realized by comp-foo.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Foo** — a fixture.\n")
    write(repo_root / "gen" / "foo" / "foo.py", FOO_SOURCE)

    assembler = (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': 'Given the foo component When its specification is read Then run is clearly described',\n"
        "        'requirement_text': 'R-FOO-001 run(a, b) MUST return a.',\n"
        "        'interface': 'run(a, b)',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler,
    )

    probe = (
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
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe)


def judge(bundle):
    return {"result": "pass", "rationale": "run is clearly described"}


def test_bare_block_documents_callables_and_language_block_is_example(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []

    library = repo_root / "specs" / "components" / "foo" / "interface" / "library.md"
    library.write_text(library_text("run(a, b, c)"), encoding="utf-8")

    report2 = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)
    assert field(report2, "interface_drift") is True
    findings = list(field(report2, "interface_drift_findings"))
    assert findings, "expected a drift finding for run(a, b, c)"
    assert not any("build" in f for f in findings)
    assert not any("Helper" in f for f in findings)
    assert field(report2, "overall") == "fail"