# hotdocs-criterion: sha256:1778d3326680aa485fe691927cf9bfa256040816827a15d386eed3ecf509f6bb
import json
from pathlib import Path

import verifier_orchestrator


SLUG = "drift-fix"
COMPONENT_ID = "comp-drift-fix"
MODULE = "drift_fix"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-DRIFT-001',\n"
        "        'criterion_text': 'Given x When y Then z',\n"
        "        'requirement_text': 'R-DRIFT-001 text',\n"
        "        'interface': 'interface text',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def build_fixture(repo_root, module_source):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Drift Fixture\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-DRIFT]\n"
        "---\n"
        "\n"
        "# Drift Fixture\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component for interface drift.\n",
    )
    write(
        repo_root / "specs" / "product" / "drift.md",
        "---\n"
        "id: P-DRIFT\n"
        "title: Drift capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-DRIFT\n"
        "\n"
        "A capability the fixture realizes.\n",
    )
    write(
        comp / "requirements" / "R-DRIFT-001.md",
        "# R-DRIFT-001\n"
        "\n"
        "**R-DRIFT-001** - The component MUST be documented clearly.\n",
    )
    write(
        comp / "acceptance" / "AC-DRIFT-001.md",
        "# AC-DRIFT-001\n"
        "\n"
        "Covers: R-DRIFT-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the component's documentation\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "run_job(alpha, beta) -> int\n"
        "missing_fn(x)\n"
        "```\n"
        "\n"
        "An example, never documentation:\n"
        "\n"
        "```python\n"
        "ignored_fn(a)\n"
        "```\n",
    )
    write(repo_root / "gen" / SLUG / (MODULE + ".py"), module_source)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )


def judge(bundle):
    return {"result": "pass", "rationale": "clear enough"}


def run_verify(repo_root):
    return verifier_orchestrator.verify(COMPONENT_ID, repo_root, judge=judge)


def test_interface_drift_fails_verdict(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(
        repo_root,
        "def run_job(alpha):\n"
        "    return 1\n",
    )

    report = run_verify(repo_root)

    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"

    file_rel = "gen/" + SLUG + "/" + MODULE + ".py"
    expected = [
        "run_job(alpha, beta) is documented, but " + file_rel + " defines run_job(alpha)",
        "missing_fn(x) is documented, but " + file_rel + " does not define it",
    ]
    assert list(field(report, "interface_drift_findings")) == expected

    as_dict = report.to_dict()
    assert as_dict["interface_drift"] is True
    assert as_dict["overall"] == "fail"
    json.dumps(as_dict)


def test_matching_interface_has_no_drift(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(
        repo_root,
        "def run_job(alpha, beta):\n"
        "    return alpha\n"
        "\n"
        "\n"
        "def missing_fn(x):\n"
        "    return x\n",
    )

    report = run_verify(repo_root)

    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []