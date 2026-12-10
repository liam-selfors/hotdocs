# hotdocs-criterion: sha256:58cfd6d1751eba050a9d0ea9cf7f3795a2fd1765552a16c58e9da72efd11d394
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-WIDGET-001',\n"
    "        'criterion_text': 'Given a widget\\nWhen it is summed\\nThen it is fine',\n"
    "        'requirement_text': 'R-WIDGET-001 widget_sum adds numbers.',\n"
    "        'interface': 'widget_sum(a, b)',\n"
    "        'glossary': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "    }\n"
)

PROBE_SOURCE = (
    "class ProbeReport:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "    def to_dict(self):\n"
    "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return ProbeReport()\n"
)


def build_fixture(repo_root, code_source):
    comp = repo_root / "specs" / "components" / "widget"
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
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Adds numbers.\n",
    )
    write(
        repo_root / "specs" / "product" / "P-WIDGET.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "# Widget capability\n"
        "\n"
        "Users can add numbers.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Widget** - a thing.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** - `widget_sum` MUST return the sum of its arguments.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the widget spec\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "widget_sum(a, b) -> int\n"
        "```\n",
    )
    write(repo_root / "gen" / "widget" / "widget.py", code_source)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)


def passing_judge(bundle):
    return {"result": "pass", "rationale": "clear"}


def run_verify(repo_root):
    report = verifier_orchestrator.verify("comp-widget", repo_root, judge=passing_judge)
    # The JSON form must agree with the attribute form.
    as_dict = report.to_dict() if hasattr(report, "to_dict") else report
    json.dumps(as_dict)
    return report, as_dict


def test_parameter_mismatch_is_interface_drift_and_fails(tmp_path):
    repo_root = tmp_path / "repo"
    build_fixture(
        repo_root,
        "def widget_sum(a):\n"
        "    return a\n",
    )
    report, as_dict = run_verify(repo_root)
    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"
    assert as_dict["interface_drift"] is True
    assert as_dict["overall"] == "fail"


def test_missing_callable_is_interface_drift_and_fails(tmp_path):
    repo_root = tmp_path / "repo"
    build_fixture(
        repo_root,
        "def widget_total(a, b):\n"
        "    return a + b\n",
    )
    report, as_dict = run_verify(repo_root)
    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"
    assert as_dict["interface_drift"] is True
    assert as_dict["overall"] == "fail"


def test_matching_interface_is_not_drift(tmp_path):
    repo_root = tmp_path / "repo"
    build_fixture(
        repo_root,
        "def widget_sum(a, b):\n"
        "    return a + b\n"
        "\n"
        "\n"
        "def widget_extra(z):\n"
        "    return z\n",
    )
    report, as_dict = run_verify(repo_root)
    assert field(report, "interface_drift") is False
    assert as_dict["interface_drift"] is False