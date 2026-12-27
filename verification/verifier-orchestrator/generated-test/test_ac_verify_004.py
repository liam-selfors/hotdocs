# hotdocs-criterion: sha256:770a0896b4c6dcc9d3691f40aca0c7a6abc36d5554e40ca6aee0f1b390154cfd
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "`" * 3


def build_fixture(repo_root):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Qux** - a fixture term.\n")

    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "The qux capability.\n",
    )

    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component for interface drift.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - The qux documentation MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: llm-judge\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given the qux documentation\n"
        "When a reader reads it\n"
        "Then it is clear\n"
        + FENCE + "\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        + FENCE + "\n"
        "run(a, b) -> int\n"
        "stop(x) -> None\n"
        + FENCE + "\n"
        "\n"
        "An example, never documentation:\n"
        "\n"
        + FENCE + "python\n"
        "ghost(z)\n"
        + FENCE + "\n",
    )

    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def run(a):\n"
        "    return a\n"
        "\n"
        "\n"
        "def helper(q):\n"
        "    return q\n",
    )

    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": "Given the qux documentation When a reader reads it Then it is clear",
        "requirement_text": "The qux documentation MUST be clear.",
        "interface": "run(a, b) -> int",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    result = dict(BUNDLE)\n"
        "    result['component_id'] = component_id\n"
        "    result['criterion_id'] = criterion_id\n"
        "    return result\n",
    )

    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return " + repr({"ok": True, "findings": []}) + "\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n",
    )


def judge(bundle):
    return {"result": "pass", "rationale": "The documentation is clear."}


def test_interface_drift_fails_verdict(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify("comp-qux", repo_root, judge=judge)

    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"

    findings = list(field(report, "interface_drift_findings"))
    assert findings == [
        "run(a, b) is documented, but gen/qux/qux.py defines run(a)",
        "stop(x) is documented, but gen/qux/qux.py does not define it",
    ]
    # An example block's callable and an undocumented public name are never drift.
    assert not any("ghost" in f for f in findings)
    assert not any("helper" in f for f in findings)

    as_dict = report.to_dict()
    assert as_dict["interface_drift"] is True
    assert as_dict["overall"] == "fail"
    assert as_dict["interface_drift_findings"] == findings