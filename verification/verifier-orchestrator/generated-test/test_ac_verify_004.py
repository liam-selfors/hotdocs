# hotdocs-criterion: sha256:784c12fdf166c529cf1a55a082f9e2827d672966c5f220693931dc76ca4e14eb
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    root = Path(repo_root)

    write(root / "specs" / "glossary.md", "# Glossary\n\n- **Qux** — a fixture term.\n")

    write(
        root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Users can run qux.\n",
    )

    comp = root / "specs" / "components" / "qux"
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
        "Runs qux.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** — `run_qux` MUST be clear about what it does.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the qux interface\n"
        "When a reviewer reads it\n"
        "Then it is clear what run_qux does\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "run_qux(a, b) -> int\n"
        "missing_qux(x) -> str\n"
        "```\n",
    )

    # Generated code: run_qux has the wrong parameter list, missing_qux is absent.
    write(
        root / "gen" / "qux" / "qux.py",
        "def run_qux(a):\n"
        "    return a\n",
    )

    # Stand-in spec-bundle-assembler: assemble_criterion returns a full CriterionBundle mapping.
    log_path = root / "assembler.log"
    assembler_source = (
        "from pathlib import Path\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(criterion_id) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': 'Given the qux interface When a reviewer reads it Then it is clear',\n"
        "        'requirement_text': 'run_qux MUST be clear about what it does.',\n"
        "        'interface': 'run_qux(a, b) -> int',\n"
        "        'glossary': 'Qux',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    write(root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source)
    return root


def judge(bundle):
    return {"result": "pass", "rationale": "clear"}


def test_interface_drift_fails_overall_verdict(tmp_path):
    repo_root = build_fixture(tmp_path / "repo")

    report = verifier_orchestrator.verify("comp-qux", repo_root, judge=judge)

    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"

    findings = list(field(report, "interface_drift_findings"))
    assert findings == [
        "run_qux(a, b) is documented, but gen/qux/qux.py defines run_qux(a)",
        "missing_qux(x) is documented, but gen/qux/qux.py does not define it",
    ]

    as_dict = report.to_dict()
    assert as_dict["interface_drift"] is True
    assert as_dict["overall"] == "fail"
    json.dumps(as_dict)