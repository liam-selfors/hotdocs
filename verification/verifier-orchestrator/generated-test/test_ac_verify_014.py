# hotdocs-criterion: sha256:4dcb38f47562bcb3d3b33380c4a20d98fbd5e0bd955854d77a0b72a3d85a8aeb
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
    here = Path(verifier_orchestrator.__file__).resolve().parents[1]
    return (here / "spec-bundle-assembler").resolve().parents[1]


def component_md():
    return (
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
        "A fixture component whose code differs between two repo roots.\n"
    )


def capability_md():
    return (
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "The qux capability.\n"
    )


def library_md():
    return (
        "# Library\n"
        "\n"
        "```\n"
        "qux_value(n)\n"
        "qux_extra(a, b)\n"
        "```\n"
        "\n"
        "`qux_value` returns an object whose `value` field is 1.\n"
    )


def requirement_md():
    return (
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - `qux_value(n)` MUST return an object whose `value` is 1.\n"
    )


def acceptance_md():
    fence = "```"
    return (
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: compiled\n"
        "\n"
        + fence + "gherkin\n"
        "Given a n is 5\n"
        "When qux_value is invoked with [n]\n"
        "Then value equals 1\n"
        + fence + "\n"
    )


def code_matching():
    return (
        "from types import SimpleNamespace\n"
        "\n"
        "\n"
        "def qux_value(n):\n"
        "    return SimpleNamespace(value=1)\n"
        "\n"
        "\n"
        "def qux_extra(a, b):\n"
        "    return a\n"
    )


def code_drifted():
    return (
        "from types import SimpleNamespace\n"
        "\n"
        "\n"
        "def qux_value(n):\n"
        "    return SimpleNamespace(value=2)\n"
        "\n"
        "\n"
        "def qux_extra(a):\n"
        "    return a\n"
    )


def build_fixture(root, code):
    root.mkdir(parents=True, exist_ok=True)
    comp = root / "specs" / "components" / SLUG
    write(comp / "component.md", component_md())
    write(comp / "interface" / "library.md", library_md())
    write(comp / "requirements" / "R-QUX-001.md", requirement_md())
    write(comp / "acceptance" / "AC-QUX-001.md", acceptance_md())
    write(root / "specs" / "product" / "qux.md", capability_md())
    write(root / "gen" / SLUG / "qux.py", code)
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = root / "pipeline" / "criterion-compiler"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return root.resolve()


def compiled_result(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    entry = matches[0]
    assert field(entry, "kind") == "compiled"
    return field(entry, "result")


def assert_matching(report):
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []
    assert compiled_result(report) == "pass"


def assert_drifted(report):
    assert field(report, "interface_drift") is True
    findings = list(field(report, "interface_drift_findings"))
    assert findings, findings
    assert any("qux_extra" in f for f in findings), findings
    assert compiled_result(report) == "fail"


def test_each_repo_root_verifies_its_own_code(tmp_path):
    root_one = build_fixture(tmp_path / "one", code_matching())
    root_two = build_fixture(tmp_path / "two", code_drifted())

    first = verifier_orchestrator.verify(COMPONENT_ID, root_one)
    assert field(first, "component_id") == COMPONENT_ID
    assert_matching(first)

    second = verifier_orchestrator.verify(COMPONENT_ID, root_two)
    assert field(second, "component_id") == COMPONENT_ID
    assert_drifted(second)

    third = verifier_orchestrator.verify(COMPONENT_ID, root_one)
    assert_matching(third)