# hotdocs-criterion: sha256:1a7df330d65016093e03d58b3a944bd00f783b83402da190a4596b744b4adc37
import json
import numbers
from pathlib import Path

import verifier_orchestrator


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
        "        'covers': 'R-' + criterion_id[3:],\n"
        "        'criterion_text': 'Given a widget\\nWhen it is checked\\nThen it exists',\n"
        "        'requirement_text': 'The widget MUST exist.',\n"
        "        'interface': '# Library\\n\\nwidget_value() -> int\\n',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "    }\n"
    )


def probe_source():
    return (
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n"
    )


def authored_test_source():
    return (
        "import widget\n"
        "\n"
        "\n"
        "def test_widget_value():\n"
        "    assert widget.widget_value() == 7\n"
    )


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
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns a widget value.\n",
    )
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-WIDGET\n"
        "\n"
        "Users can get a widget value.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n**R-WIDGET-001** — `widget_value()` MUST return 7.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-002.md",
        "# R-WIDGET-002\n\n**R-WIDGET-002** — The widget MUST be clearly documented.\n",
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
        "When widget_value is called\n"
        "Then it returns 7\n"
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
        "Given the widget spec\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nwidget_value() -> int\n```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        repo_root / "gen" / "widget" / "widget.py",
        "def widget_value():\n    return 7\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def test_verify_produces_exactly_one_report(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    author_log = tmp_path / "author.log"
    judge_log = tmp_path / "judge.log"

    def test_author(bundle):
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "component_id": "comp-widget",
            "criterion_id": "AC-WIDGET-001",
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/widget/generated-test/test_ac_widget_001.py",
                "content": authored_test_source(),
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    def judge(bundle):
        with open(judge_log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {"result": "pass", "rationale": "clear enough"}

    report = verifier_orchestrator.verify(
        "comp-widget", repo_root, judge=judge, test_author=test_author
    )

    # Exactly one report: a single object, not a collection of reports.
    assert report is not None
    assert not isinstance(report, (list, tuple, set))
    assert field(report, "component_id") == "comp-widget"

    # Per-criterion results.
    criteria = field(report, "criteria")
    assert isinstance(criteria, list)
    ids = [field(c, "id") for c in criteria]
    assert sorted(ids) == ["AC-WIDGET-001", "AC-WIDGET-002"]
    for c in criteria:
        assert field(c, "result") in ("pass", "fail", "skipped")
    by_id = {field(c, "id"): c for c in criteria}
    assert field(by_id["AC-WIDGET-001"], "kind") == "generated-test"
    assert field(by_id["AC-WIDGET-001"], "covers") == "R-WIDGET-001"
    assert field(by_id["AC-WIDGET-002"], "kind") == "llm-judge"
    assert field(by_id["AC-WIDGET-002"], "covers") == "R-WIDGET-002"

    # Mutation score.
    score = field(report, "mutation_score")
    assert score is None or (
        isinstance(score, numbers.Real)
        and not isinstance(score, bool)
        and 0.0 <= score <= 1.0
    )

    # Interface drift.
    assert isinstance(field(report, "interface_drift"), bool)

    # Declared assets (run environment's).
    assert isinstance(field(report, "assets"), list)

    # Overall verdict.
    assert field(report, "overall") in ("pass", "fail")

    # The JSON form is one document carrying the same fields.
    data = report.to_dict()
    assert isinstance(data, dict)
    round_tripped = json.loads(json.dumps(data))
    for key in (
        "component_id",
        "criteria",
        "mutation_score",
        "interface_drift",
        "assets",
        "overall",
    ):
        assert key in round_tripped
    assert round_tripped["component_id"] == "comp-widget"
    assert sorted(c["id"] for c in round_tripped["criteria"]) == [
        "AC-WIDGET-001",
        "AC-WIDGET-002",
    ]
    assert round_tripped["overall"] == field(report, "overall")
    assert round_tripped["interface_drift"] == field(report, "interface_drift")
    assert round_tripped["mutation_score"] == score