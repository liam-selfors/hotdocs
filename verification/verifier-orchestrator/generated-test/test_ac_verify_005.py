# hotdocs-criterion: sha256:3c3750ad20dc4cb6eb5c0011e4e9b0f1a4768b41c945e7b7d71e1e6262379404
import shutil
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    covers = " + repr({"AC-WIDGET-001": "R-WIDGET-001", "AC-WIDGET-002": "R-WIDGET-002"}) + ".get(criterion_id, '')\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': covers,\n"
    "        'criterion_text': " + repr("Given a widget\nWhen it is checked\nThen it is present") + ",\n"
    "        'requirement_text': " + repr("The widget MUST exist.") + ",\n"
    "        'interface': " + repr("# Library\n\nThe module widget has no public functions.") + ",\n"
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
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return ProbeReport()\n"
)

PASSING_TEST_SOURCE = (
    "def test_widget_present():\n"
    "    assert True\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "widget"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture widget.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module widget has no public functions.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n**R-WIDGET-001** — The widget MUST exist.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-002.md",
        "# R-WIDGET-002\n\n**R-WIDGET-002** — The widget's docs MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a widget\n"
        "When it is checked\n"
        "Then it is present\n"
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
        "Given the widget's documentation\n"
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
        "owners: [team]\n"
        "---\n"
        "# P-WIDGET\n"
        "\n"
        "The widget capability.\n",
    )
    # The component's own code: empty, so there are no mutation sites
    # and the mutation score is 1.0.
    write(repo_root / "gen" / "widget" / "widget.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)

    live = (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    if src.is_dir():
        shutil.copytree(
            src,
            repo_root / "pipeline" / "criterion-compiler",
            ignore=shutil.ignore_patterns("__pycache__"),
        )


def author_stub(bundle):
    return {
        "model": "stub-model",
        "seed": 0,
        "prompt_version": "v1",
        "cache_hit": False,
        "model_call_error": None,
        "file": {
            "path": "verification/widget/generated-test/test_ac_widget_001.py",
            "content": PASSING_TEST_SOURCE,
        },
    }


def test_skipped_llm_judge_alone_does_not_fail_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify(
        "comp-widget", repo_root, judge=None, test_author=author_stub
    )

    criteria = {field(c, "id"): c for c in field(report, "criteria")}

    # Preconditions of the Given clause.
    assert field(criteria["AC-WIDGET-001"], "kind") == "generated-test"
    assert field(criteria["AC-WIDGET-001"], "result") == "pass"
    assert field(criteria["AC-WIDGET-002"], "kind") == "llm-judge"
    assert field(criteria["AC-WIDGET-002"], "result") == "skipped"
    for c in criteria.values():
        if field(c, "kind") in ("compiled", "generated-test"):
            assert field(c, "result") == "pass"
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") == 1.0

    # Then: the overall verdict is pass.
    assert field(report, "overall") == "pass"