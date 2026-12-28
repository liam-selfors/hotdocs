# hotdocs-criterion: sha256:df2220a738243efd4d50db0006cb5f8bc333c3967142c028dbf948fe525fa031
"""AC-VERIFY-014: two repo_roots holding a component of the same slug but
different code, verified in turn in one process, each get results that
reflect their own repo_root's code (R-VERIFY-013)."""

import shutil
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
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


def interface_text():
    return (
        "# Library\n"
        "\n"
        "```\n"
        "compute(x)\n"
        "```\n"
        "\n"
        "`compute` returns an object whose `value` attribute is `1`.\n"
    )


def requirement_text():
    return (
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** \u2014 `compute(x)` MUST return an object whose `value`\n"
        "  attribute is `1`.\n"
    )


def criterion_text():
    return (
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a seed is 0\n"
        "When compute is invoked with [seed]\n"
        "Then value equals 1\n"
        "```\n"
    )


def assembler_source():
    bundle_fields = (
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr("R-QUX-001") + ",\n"
        "        'criterion_text': " + repr(criterion_text()) + ",\n"
        "        'requirement_text': " + repr(requirement_text()) + ",\n"
        "        'interface': " + repr(interface_text()) + ",\n"
        "        'glossary': " + repr("") + ",\n"
        "        'dependency_interfaces': dict(),\n"
        "        'testing': " + repr("") + ",\n"
        "        'fixtures': dict(),\n"
    )
    return (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(**{\n"
        + bundle_fields
        + "    })\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return dict(ok=True, findings=[])\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def code_matching_interface():
    return (
        "class Result:\n"
        "    def __init__(self, value):\n"
        "        self.value = value\n"
        "\n"
        "\n"
        "def compute(x):\n"
        "    return Result(1)\n"
    )


def code_drifting_from_interface():
    # No `compute` at all: the documented callable is missing, so this
    # repo_root's code drifts and its compiled criterion cannot pass.
    return (
        "class Result:\n"
        "    def __init__(self, value):\n"
        "        self.value = value\n"
        "\n"
        "\n"
        "def calculate(x):\n"
        "    return Result(2)\n"
    )


def build_fixture(repo_root, code):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [test-team]\n"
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
    write(comp / "interface" / "library.md", interface_text())
    write(comp / "requirements" / "R-QUX-001.md", requirement_text())
    write(comp / "acceptance" / "AC-QUX-001.md", criterion_text())
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "A user can compute a value.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")

    # The code under test, differing between the two repo_roots.
    write(repo_root / "gen" / SLUG / "qux.py", code)

    # Stand-in dependencies at the paths verify loads them from.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())

    # The real criterion compiler, copied into repo_root (D339).
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))


def criterion_result(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    return field(matches[0], "result")


def assert_matching(report):
    assert field(report, "component_id") == COMPONENT_ID
    assert field(report, "interface_drift") is False, field(
        report, "interface_drift_findings"
    )
    assert list(field(report, "interface_drift_findings")) == []
    assert criterion_result(report) == "pass", field(report, "criteria")


def assert_drifting(report):
    assert field(report, "component_id") == COMPONENT_ID
    assert field(report, "interface_drift") is True
    findings = list(field(report, "interface_drift_findings"))
    assert findings, findings
    assert any("compute" in f for f in findings), findings
    assert criterion_result(report) == "fail", field(report, "criteria")


def test_same_slug_in_two_repo_roots_never_share_a_module(tmp_path):
    root_a = tmp_path / "root_a"
    root_b = tmp_path / "root_b"
    root_a.mkdir()
    root_b.mkdir()
    build_fixture(root_a, code_matching_interface())
    build_fixture(root_b, code_drifting_from_interface())

    report_a = verifier_orchestrator.verify(COMPONENT_ID, root_a)
    assert_matching(report_a)

    report_b = verifier_orchestrator.verify(COMPONENT_ID, root_b)
    assert_drifting(report_b)

    # And back again: root_b's module must not have replaced root_a's.
    report_a_again = verifier_orchestrator.verify(COMPONENT_ID, root_a)
    assert_matching(report_a_again)