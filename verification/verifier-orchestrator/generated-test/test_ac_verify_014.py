# hotdocs-criterion: sha256:8e356d3ea33ca5cf4d331752e2199626e26a1f405f56065a8b9229fcc3b4001b
"""AC-VERIFY-014: two repo_roots with a same-slug component never share a module.

Given two repo_root directories, each with a component of the same slug
but different code, when verify runs against each in turn in the same
process, each call's interface_drift and compiled-criterion results
reflect its own repo_root's code (R-VERIFY-013).
"""

import shutil
from pathlib import Path

import verifier_orchestrator


SLUG = "qux"
COMPONENT_ID = "comp-qux"
CRITERION_ID = "AC-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]


def build_fixture(repo_root, module_source):
    comp = repo_root / "specs" / "components" / SLUG

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Qux** \u2014 a fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux-capability.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "A user can compute a value.\n",
    )
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Computes a value.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "compute(x)\n"
        "```\n"
        "\n"
        "`compute` returns the integer 1.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** \u2014 `compute(x)` MUST return the integer 1.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a seed is 1\n"
        "When compute is invoked with [1]\n"
        "Then real equals 1\n"
        "```\n",
    )

    write(repo_root / "gen" / SLUG / "qux.py", module_source)

    src = live_root() / "pipeline" / "criterion-compiler"
    shutil.copytree(
        src,
        repo_root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )


def criterion_entry(report, criterion_id):
    for c in field(report, "criteria"):
        if field(c, "id") == criterion_id:
            return c
    raise AssertionError(
        "criterion " + repr(criterion_id) + " not in report: "
        + repr(field(report, "criteria"))
    )


def test_same_slug_in_two_repo_roots_never_share_a_module(tmp_path):
    root_a = tmp_path / "repo_a"
    root_b = tmp_path / "repo_b"
    root_a.mkdir()
    root_b.mkdir()

    # Repo A: matches the documented interface and returns 1.
    build_fixture(
        root_a,
        "def compute(x):\n"
        "    return 1\n",
    )
    # Repo B: same slug and module name, but a different signature and
    # a different return value.
    build_fixture(
        root_b,
        "def compute(x, y=0):\n"
        "    return 2\n",
    )

    report_a = verifier_orchestrator.verify(COMPONENT_ID, root_a)
    report_b = verifier_orchestrator.verify(COMPONENT_ID, root_b)

    # Repo A's own code: no drift, criterion passes.
    assert field(report_a, "interface_drift") is False, (
        field(report_a, "interface_drift_findings")
    )
    assert list(field(report_a, "interface_drift_findings")) == []
    entry_a = criterion_entry(report_a, CRITERION_ID)
    assert field(entry_a, "kind") == "compiled"
    assert field(entry_a, "result") == "pass", entry_a

    # Repo B's own code: drift on compute, criterion fails.
    assert field(report_b, "interface_drift") is True
    findings_b = list(field(report_b, "interface_drift_findings"))
    assert findings_b, "repo B's compute(x, y=0) should drift from compute(x)"
    assert any("compute" in f for f in findings_b), findings_b
    entry_b = criterion_entry(report_b, CRITERION_ID)
    assert field(entry_b, "kind") == "compiled"
    assert field(entry_b, "result") == "fail", entry_b