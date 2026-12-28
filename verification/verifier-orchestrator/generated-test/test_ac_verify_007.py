# hotdocs-criterion: sha256:502fa8c438aec1b85a84d78b8bcd9aefcfb19f35a030cfdcb453c1f3ac27befe
import json
import sys
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux-gauge"
SLUG = "qux-gauge"
MODULE = "qux_gauge"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def generated_test_source():
    return (
        "import " + MODULE + "\n"
        "\n"
        "\n"
        "def test_gauge_value_is_seven():\n"
        "    assert " + MODULE + ".gauge_value() == 7\n"
    )


def build_fixture(root):
    log_dir = root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    author_log = log_dir / "test_author.log"
    judge_log = log_dir / "judge.log"

    comp = root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Qux Gauge\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux Gauge\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Reports a gauge value.\n",
    )
    write(
        root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "The product reads a gauge.\n",
    )
    write(root / "specs" / "glossary.md", "# Glossary\n\n- **Gauge** - a value.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - gauge_value MUST return 7.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - The spec MUST be clear.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "gauge_value() -> int\n"
        "```\n"
        "\n"
        "Returns the gauge value.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the gauge module\n"
        "When gauge_value is called\n"
        "Then it returns 7\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-002.md",
        "# AC-QUX-002\n"
        "\n"
        "Covers: R-QUX-002\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the component spec\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )

    # Code under test.
    write(
        root / "gen" / SLUG / (MODULE + ".py"),
        "def gauge_value():\n"
        "    return 7\n",
    )

    # spec-bundle-assembler stand-in.
    write(
        root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "COVERS = " + repr({"AC-QUX-001": "R-QUX-001", "AC-QUX-002": "R-QUX-002"}) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': 'Given the gauge module When called Then 7',\n"
        "        'requirement_text': 'gauge_value MUST return 7.',\n"
        "        'interface': 'gauge_value() -> int',\n"
        "        'glossary': 'Gauge - a value.',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )

    # test-probe stand-in: always ok.
    write(
        root / "gen" / "test-probe" / "test_probe.py",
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
        "    return ProbeReport()\n",
    )

    source = generated_test_source()
    alog = str(author_log)
    jlog = str(judge_log)

    def test_author(bundle):
        with open(alog, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "component_id": COMPONENT_ID,
            "criterion_id": "AC-QUX-001",
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {"path": "verification/qux-gauge/generated-test/test_ac_qux_001.py",
                     "content": source},
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    def judge(bundle):
        with open(jlog, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {"result": "pass", "rationale": "clear"}

    return test_author, judge


def check_report_dict(d):
    assert isinstance(d, dict)
    assert d["component_id"] == COMPONENT_ID

    criteria = d["criteria"]
    assert isinstance(criteria, list)
    ids = [field(c, "id") for c in criteria]
    assert sorted(ids) == ["AC-QUX-001", "AC-QUX-002"]
    assert len(set(ids)) == len(ids)
    kinds = {field(c, "id"): field(c, "kind") for c in criteria}
    assert kinds["AC-QUX-001"] == "generated-test"
    assert kinds["AC-QUX-002"] == "llm-judge"
    for c in criteria:
        assert field(c, "result") in ("pass", "fail", "skipped")

    assert "mutation_score" in d
    ms = d["mutation_score"]
    assert ms is None or (isinstance(ms, (int, float)) and not isinstance(ms, bool) and 0.0 <= ms <= 1.0)

    assert "interface_drift" in d
    assert isinstance(d["interface_drift"], bool)

    assert "assets" in d
    assert isinstance(d["assets"], list)

    assert d["overall"] in ("pass", "fail")


def test_verify_produces_exactly_one_report(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    test_author, judge = build_fixture(root)

    report = verifier_orchestrator.verify(COMPONENT_ID, root, judge=judge, test_author=test_author)

    # Exactly one report: a single object, not a collection of reports.
    assert not isinstance(report, (list, tuple, set))
    assert hasattr(report, "to_dict")

    d = report.to_dict()
    # The JSON form is one serializable document.
    d = json.loads(json.dumps(d))
    check_report_dict(d)

    # Attribute access matches the JSON form.
    assert field(report, "overall") == d["overall"]
    assert field(report, "interface_drift") == d["interface_drift"]
    assert field(report, "mutation_score") == d["mutation_score"]
    attr_ids = sorted(field(c, "id") for c in field(report, "criteria"))
    assert attr_ids == ["AC-QUX-001", "AC-QUX-002"]


def test_cli_json_prints_exactly_one_report(tmp_path, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    build_fixture(root)

    code = verifier_orchestrator.main([COMPONENT_ID, "--repo-root=" + str(root), "--format=json"])
    out = capsys.readouterr().out

    # json.loads fails if stdout holds anything but one JSON document.
    d = json.loads(out)
    check_report_dict(d)
    assert code == (0 if d["overall"] == "pass" else 1)