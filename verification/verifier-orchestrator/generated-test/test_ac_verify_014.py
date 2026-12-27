# hotdocs-criterion: sha256:d1e31cdf730eb16173e1da9fbfbe5a07898dc7e540e5dfc6f081b9dba5bb394d
"""AC-VERIFY-014: two repo_roots, same slug, different code, one process.

Each verify call's interface_drift and compiled-criterion results must
reflect its own repo_root's code (R-VERIFY-013: modules cached, if at
all, keyed by (repo_root, module_name), never module_name alone).
"""

import shutil
from pathlib import Path

import verifier_orchestrator


SLUG = "widget"
COMPONENT_ID = "comp-widget"
CRITERION_ID = "AC-WIDGET-001"
REQUIREMENT_ID = "R-WIDGET-001"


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


CODE_MATCHING = (
    "import types\n"
    "\n"
    "\n"
    "def compute(x):\n"
    "    return types.SimpleNamespace(value=x + 1)\n"
)

CODE_DRIFTED = (
    "import types\n"
    "\n"
    "\n"
    "def other(x):\n"
    "    return types.SimpleNamespace(value=x + 1)\n"
)

LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "compute(x)\n"
    "```\n"
    "\n"
    "`compute` returns an object whose `value` is `x + 1`.\n"
)

REQUIREMENT_MD = (
    "# " + REQUIREMENT_ID + "\n"
    "\n"
    "**" + REQUIREMENT_ID + "** — `compute(x)` MUST return an object whose\n"
    "`value` is `x + 1`.\n"
)

ACCEPTANCE_MD = (
    "# " + CRITERION_ID + "\n"
    "\n"
    "Covers: " + REQUIREMENT_ID + "\n"
    "Kind: compiled\n"
    "\n"
    "```gherkin\n"
    "Given a seed is 1\n"
    "When compute is invoked with [seed]\n"
    "Then value equals 2\n"
    "```\n"
)

COMPONENT_MD = (
    "---\n"
    "id: " + COMPONENT_ID + "\n"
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
    "Computes a value from a number.\n"
)

PRODUCT_MD = (
    "---\n"
    "id: P-WIDGET\n"
    "title: Widget capability\n"
    "status: draft\n"
    "owners: [test-team]\n"
    "---\n"
    "\n"
    "# Widget capability\n"
    "\n"
    "Users can compute a value.\n"
)


def assembler_source():
    bundle_repr = repr({
        "covers": REQUIREMENT_ID,
        "criterion_text": ACCEPTANCE_MD,
        "requirement_text": REQUIREMENT_MD,
        "interface": LIBRARY_MD,
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    })
    return (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = dict(" + bundle_repr + ")\n"
        "    bundle['component_id'] = component_id\n"
        "    bundle['criterion_id'] = criterion_id\n"
        "    return bundle\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def build_fixture(repo_root, code):
    comp = repo_root / "specs" / "components" / SLUG
    write(comp / "component.md", COMPONENT_MD)
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", LIBRARY_MD)
    write(comp / "requirements" / (REQUIREMENT_ID + ".md"), REQUIREMENT_MD)
    write(comp / "acceptance" / (CRITERION_ID + ".md"), ACCEPTANCE_MD)
    write(repo_root / "specs" / "product" / "widget-capability.md", PRODUCT_MD)
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Widget** — a thing.\n")

    write(repo_root / "gen" / SLUG / "widget.py", code)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())

    src = live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))


def criterion_result(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    entry = matches[0]
    assert field(entry, "kind") == "compiled", entry
    return field(entry, "result"), entry


def assert_matching(report):
    assert field(report, "component_id") == COMPONENT_ID
    assert field(report, "interface_drift") is False, field(
        report, "interface_drift_findings"
    )
    assert list(field(report, "interface_drift_findings")) == []
    result, entry = criterion_result(report)
    assert result == "pass", entry


def assert_drifted(report):
    assert field(report, "component_id") == COMPONENT_ID
    assert field(report, "interface_drift") is True
    findings = list(field(report, "interface_drift_findings"))
    assert findings, findings
    assert any("compute" in f for f in findings), findings
    result, entry = criterion_result(report)
    assert result == "fail", entry


def test_each_repo_root_uses_its_own_code(tmp_path):
    root_a = tmp_path / "a"
    root_b = tmp_path / "b"
    build_fixture(root_a, CODE_MATCHING)
    build_fixture(root_b, CODE_DRIFTED)

    report_a = verifier_orchestrator.verify(COMPONENT_ID, root_a)
    assert_matching(report_a)

    report_b = verifier_orchestrator.verify(COMPONENT_ID, root_b)
    assert_drifted(report_b)

    report_a_again = verifier_orchestrator.verify(COMPONENT_ID, root_a)
    assert_matching(report_a_again)


def test_each_repo_root_uses_its_own_code_reverse_order(tmp_path):
    root_a = tmp_path / "a"
    root_b = tmp_path / "b"
    build_fixture(root_a, CODE_DRIFTED)
    build_fixture(root_b, CODE_MATCHING)

    report_a = verifier_orchestrator.verify(COMPONENT_ID, root_a)
    assert_drifted(report_a)

    report_b = verifier_orchestrator.verify(COMPONENT_ID, root_b)
    assert_matching(report_b)