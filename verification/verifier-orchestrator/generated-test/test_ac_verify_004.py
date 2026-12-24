# hotdocs-criterion: sha256:8a14446816b870bdb03f68f5ad9fb207df8b742fc6da5e6f406e8770ca0c1ec4
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_MD = (
    "---\n"
    "id: comp-widget\n"
    "title: Widget\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "realizes: [P-WIDGET]\n"
    "---\n"
    "\n"
    "# Widget\n"
    "\n"
    "## Purpose\n"
    "\n"
    "A fixture component whose generated code is checked for interface drift.\n"
)

CAPABILITY_MD = (
    "---\n"
    "id: P-WIDGET\n"
    "title: Widget capability\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "---\n"
    "\n"
    "# P-WIDGET\n"
    "\n"
    "The product offers widgets.\n"
)

REQUIREMENT_MD = (
    "# R-WIDGET-001\n"
    "\n"
    "**R-WIDGET-001** \u2014 The widget documentation MUST be clear.\n"
)

ACCEPTANCE_MD = (
    "# AC-WIDGET-001\n"
    "\n"
    "Covers: R-WIDGET-001\n"
    "Kind: llm-judge\n"
    "\n"
    "```gherkin\n"
    "Given the widget documentation\n"
    "When a reader reads it\n"
    "Then it is clear\n"
    "```\n"
)

LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "run_thing(a, b) -> int\n"
    "```\n"
)

CONSTRAINTS_MD = "No constraints.\n"

GLOSSARY_MD = "# Glossary\n\nNo terms.\n"


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-WIDGET-001',\n"
        "        'criterion_text': " + repr(ACCEPTANCE_MD) + ",\n"
        "        'requirement_text': " + repr(REQUIREMENT_MD) + ",\n"
        "        'interface': " + repr(LIBRARY_MD) + ",\n"
        "        'glossary': " + repr(GLOSSARY_MD) + ",\n"
        "        'dependency_interfaces': dict(),\n"
        "        'testing': '',\n"
        "        'fixtures': dict(),\n"
        "    }\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, module_source):
    comp = repo_root / "specs" / "components" / "widget"
    write(comp / "component.md", COMPONENT_MD)
    write(comp / "constraints.md", CONSTRAINTS_MD)
    write(comp / "requirements" / "R-WIDGET-001.md", REQUIREMENT_MD)
    write(comp / "acceptance" / "AC-WIDGET-001.md", ACCEPTANCE_MD)
    write(comp / "interface" / "library.md", LIBRARY_MD)
    write(repo_root / "specs" / "product" / "P-WIDGET.md", CAPABILITY_MD)
    write(repo_root / "specs" / "glossary.md", GLOSSARY_MD)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "widget" / "widget.py", module_source)


def passing_judge(bundle):
    return {"result": "pass", "rationale": "clear"}


def run_verify(repo_root):
    return verifier_orchestrator.verify("comp-widget", Path(repo_root), judge=passing_judge)


def test_parameter_mismatch_is_interface_drift_and_fails(tmp_path):
    repo_root = tmp_path / "repo"
    build_fixture(repo_root, "def run_thing(a):\n    return a\n")

    report = run_verify(repo_root)

    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"
    assert list(field(report, "interface_drift_findings")) == [
        "run_thing(a, b) is documented, but gen/widget/widget.py defines run_thing(a)"
    ]


def test_missing_callable_is_interface_drift_and_fails(tmp_path):
    repo_root = tmp_path / "repo"
    build_fixture(repo_root, "def other_thing(a, b):\n    return a\n")

    report = run_verify(repo_root)

    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"
    assert list(field(report, "interface_drift_findings")) == [
        "run_thing(a, b) is documented, but gen/widget/widget.py does not define it"
    ]