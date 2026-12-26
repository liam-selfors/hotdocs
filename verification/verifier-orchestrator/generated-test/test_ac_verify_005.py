# hotdocs-criterion: sha256:70db63aae0f127fdf2eb6b56f26e79c6bcdb6f5fba6851726cf6ed0e764b1a27
import importlib.util
import sys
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
    "        'covers': 'R-' + criterion_id[3:],\n"
    "        'criterion_text': 'criterion text for ' + criterion_id,\n"
    "        'requirement_text': 'requirement text for ' + criterion_id,\n"
    "        'interface': 'The widget module defines nothing callable.',\n"
    "        'glossary': 'Glossary.',\n"
    "        'dependency_interfaces': dict(),\n"
    "        'testing': '',\n"
    "        'fixtures': dict(),\n"
    "    }\n"
)

PROBE_SOURCE = (
    "class ProbeReport:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "\n"
    "    def to_dict(self):\n"
    "        return dict(ok=self.ok, findings=list(self.findings))\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return ProbeReport()\n"
)

AUTHORED_TEST_SOURCE = (
    "def test_widget_exists():\n"
    "    assert 1 + 1 == 2\n"
)


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "widget"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [widget-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component for verification.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `widget` defines nothing callable.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n**R-WIDGET-001** — The widget module MUST be importable.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-002.md",
        "# R-WIDGET-002\n\n**R-WIDGET-002** — The widget documentation MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the widget module\n"
        "When it is imported\n"
        "Then no error is raised\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-002.md",
        "# AC-WIDGET-002\n"
        "\n"
        "Covers: R-WIDGET-002\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the widget documentation\n"
        "When a reader reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [widget-team]\n"
        "---\n"
        "\n"
        "# P-WIDGET\n"
        "\n"
        "A widget capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing.\n")
    write(repo_root / "gen" / "widget" / "widget.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)


def test_skipped_llm_judge_alone_does_not_fail(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    log = tmp_path / "test_author.log"

    def author(bundle):
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "component_id": "comp-widget",
            "criterion_id": "AC-WIDGET-001",
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/widget/generated-test/test_ac_widget_001.py",
                "content": AUTHORED_TEST_SOURCE,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    report = verifier_orchestrator.verify(
        "comp-widget", repo_root, judge=None, test_author=author
    )

    assert log.is_file()
    assert log.read_text(encoding="utf-8").count("called") >= 1

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    assert field(criteria["AC-WIDGET-001"], "kind") == "generated-test"
    assert field(criteria["AC-WIDGET-001"], "result") == "pass"
    assert field(criteria["AC-WIDGET-002"], "kind") == "llm-judge"
    assert field(criteria["AC-WIDGET-002"], "result") == "skipped"

    assert field(report, "interface_drift") is False
    assert field(report, "interface_drift_findings") == []
    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") == 1.0
    assert field(report, "mutation_survivors") == []

    assert field(report, "overall") == "pass"
    assert report.to_dict()["overall"] == "pass"