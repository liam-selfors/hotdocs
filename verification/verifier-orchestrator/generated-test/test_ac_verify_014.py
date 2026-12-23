# hotdocs-criterion: sha256:c3c8695f0df26c438eb5220fa549963196e00ccf1e7bff854c304f8cdb594ee0
import shutil
from pathlib import Path

import verifier_orchestrator


SLUG = "widget"
COMPONENT_ID = "comp-widget"
CRITERION_ID = "AC-WIDGET-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CODE_MATCHING = (
    "class Out:\n"
    "    def __init__(self, value):\n"
    "        self.value = value\n"
    "\n"
    "\n"
    "def compute(x):\n"
    "    return Out(x + 1)\n"
)

CODE_DRIFTED = (
    "class Out:\n"
    "    def __init__(self, value):\n"
    "        self.value = value\n"
    "\n"
    "\n"
    "def compute(x, y):\n"
    "    return Out(x + y + 100)\n"
)


def build_fixture(repo_root, module_code):
    comp = repo_root / "specs" / "components" / SLUG

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** - a thing that computes.\n",
    )

    write(
        repo_root / "specs" / "product" / "widget-cap.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# P-WIDGET\n"
        "\n"
        "Users can compute widget values.\n",
    )

    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Computes widget values.\n",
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
        "`compute` returns an object whose attribute `value` is `x + 1`.\n",
    )

    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** - `compute(x)` MUST return an object whose "
        "`value` attribute is `x + 1`.\n",
    )

    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a x_value is 2\n"
        "When compute is invoked with {\"x\": x_value}\n"
        "Then value equals 3\n"
        "```\n",
    )

    write(repo_root / "gen" / SLUG / "widget.py", module_code)

    # Supply the real criterion-compiler inside repo_root (D339).
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )


def criterion(report, criterion_id):
    entries = [c for c in field(report, "criteria") if c["id"] == criterion_id]
    assert len(entries) == 1, field(report, "criteria")
    return entries[0]


def assert_matching(report):
    assert field(report, "component_id") == COMPONENT_ID
    assert field(report, "interface_drift") is False, field(
        report, "interface_drift_findings"
    )
    assert list(field(report, "interface_drift_findings")) == []
    c = criterion(report, CRITERION_ID)
    assert c["kind"] == "compiled"
    assert c["result"] == "pass", c


def assert_drifted(report):
    assert field(report, "component_id") == COMPONENT_ID
    assert field(report, "interface_drift") is True
    findings = list(field(report, "interface_drift_findings"))
    assert findings, findings
    assert any("compute" in f for f in findings), findings
    c = criterion(report, CRITERION_ID)
    assert c["kind"] == "compiled"
    assert c["result"] == "fail", c


def test_same_slug_in_two_repo_roots_never_shares_modules(tmp_path):
    repo_a = tmp_path / "repo_a"
    repo_b = tmp_path / "repo_b"
    repo_a.mkdir()
    repo_b.mkdir()
    build_fixture(repo_a, CODE_MATCHING)
    build_fixture(repo_b, CODE_DRIFTED)

    report_a = verifier_orchestrator.verify(COMPONENT_ID, repo_a)
    assert_matching(report_a)

    report_b = verifier_orchestrator.verify(COMPONENT_ID, repo_b)
    assert_drifted(report_b)

    # Back to the first repo_root: still its own code, not repo_b's.
    report_a_again = verifier_orchestrator.verify(COMPONENT_ID, repo_a)
    assert_matching(report_a_again)