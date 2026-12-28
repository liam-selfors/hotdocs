# hotdocs-criterion: sha256:1545ee46cfe25efb7c7233d6d022b7bdde07eae23133c11389a3274a383e9906
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_ID = "comp-widget"
SLUG = "widget"
GEN_CRITERION = "AC-WIDGET-001"
JUDGE_CRITERION = "AC-WIDGET-002"


AUTHORED_TEST_SOURCE = (
    "import widget\n"
    "\n"
    "\n"
    "def test_add_one_of_one_is_two():\n"
    "    assert widget.add_one(1) == 2\n"
    "\n"
    "\n"
    "def test_add_one_of_minus_one_is_zero():\n"
    "    assert widget.add_one(-1) == 0\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** — a fixture thing.\n",
    )
    write(
        repo_root / "specs" / "product" / "widgets.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widgets\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "---\n"
        "\n"
        "# Widgets\n"
        "\n"
        "Widgets add one.\n",
    )
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Adds one to a number.\n",
    )
    write(
        comp / "constraints.md",
        "# Constraints\n\nNone.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "add_one(x)\n"
        "```\n"
        "\n"
        "`add_one` returns `x + 1`.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** — `add_one(x)` MUST return `x + 1`.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-002.md",
        "# R-WIDGET-002\n"
        "\n"
        "**R-WIDGET-002** — The interface MUST be clearly written.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the number 1\n"
        "When add_one is called with it\n"
        "Then the result is 2\n"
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
        "Given the widget interface\n"
        "When a reader reads it\n"
        "Then it is clear\n"
        "```\n",
    )

    # The code under test.
    write(
        repo_root / "gen" / SLUG / "widget.py",
        "def add_one(x):\n"
        "    return x + 1\n",
    )

    # spec-bundle-assembler stand-in.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "COVERS = "
        + repr({GEN_CRITERION: "R-WIDGET-001", JUDGE_CRITERION: "R-WIDGET-002"})
        + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': 'Given the number 1 When add_one is called Then 2',\n"
        "        'requirement_text': 'add_one(x) MUST return x + 1.',\n"
        "        'interface': 'add_one(x)',\n"
        "        'glossary': 'Widget',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )

    # test-probe stand-in: always ok, no findings.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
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
        "    return _Report()\n",
    )


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "component_id": COMPONENT_ID,
            "criterion_id": GEN_CRITERION,
            "model": "fake-model",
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

    return test_author


def make_judge(log_path):
    def judge(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("judged\n")
        return {"result": "pass", "rationale": "The interface is clear."}

    return judge


def test_verify_produces_exactly_one_structured_report(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    author_log = tmp_path / "author.log"
    judge_log = tmp_path / "judge.log"

    report = verifier_orchestrator.verify(
        COMPONENT_ID,
        repo_root,
        judge=make_judge(judge_log),
        test_author=make_test_author(author_log),
    )

    # Exactly one report: a single object, not a collection of reports.
    assert report is not None
    assert not isinstance(report, (list, tuple))
    assert hasattr(report, "to_dict")

    as_dict = report.to_dict()
    assert isinstance(as_dict, dict)
    # The JSON form is one serializable document.
    reparsed = json.loads(json.dumps(as_dict))
    assert isinstance(reparsed, dict)

    assert field(report, "component_id") == COMPONENT_ID
    assert as_dict["component_id"] == COMPONENT_ID

    # Per-criterion results: one entry per criterion, each with a result.
    criteria = field(report, "criteria")
    assert isinstance(criteria, list)
    ids = [field(c, "id") for c in criteria]
    assert sorted(ids) == sorted([GEN_CRITERION, JUDGE_CRITERION])
    assert len(ids) == len(set(ids))
    for c in criteria:
        assert field(c, "result") in ("pass", "fail", "skipped")
    by_id = {field(c, "id"): c for c in criteria}
    assert field(by_id[GEN_CRITERION], "kind") == "generated-test"
    assert field(by_id[GEN_CRITERION], "covers") == "R-WIDGET-001"
    assert field(by_id[JUDGE_CRITERION], "kind") == "llm-judge"
    assert field(by_id[JUDGE_CRITERION], "covers") == "R-WIDGET-002"
    assert isinstance(as_dict["criteria"], list)
    assert len(as_dict["criteria"]) == 2

    # Mutation score.
    assert "mutation_score" in as_dict
    score = field(report, "mutation_score")
    assert score is None or isinstance(score, (int, float))
    if score is not None:
        assert 0.0 <= score <= 1.0

    # Interface drift.
    assert "interface_drift" in as_dict
    drift = field(report, "interface_drift")
    assert isinstance(drift, bool)
    findings = field(report, "interface_drift_findings")
    assert isinstance(findings, list)
    assert (findings == []) == (drift is False)

    # Declared assets: at least the implicit python asset first.
    assert "assets" in as_dict
    assets = field(report, "assets")
    assert isinstance(assets, list)
    assert len(assets) >= 1
    assert field(assets[0], "kind") == "python"

    # Overall verdict.
    assert "overall" in as_dict
    assert field(report, "overall") in ("pass", "fail")
    assert as_dict["overall"] == field(report, "overall")