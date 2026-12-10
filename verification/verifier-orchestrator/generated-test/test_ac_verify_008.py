# hotdocs-criterion: sha256:3cfddd435d16b1645cd973603a936668d85e10ade418ebd04315ddd670bf24e9
"""AC-VERIFY-008: re-running verify on unchanged content with a consistent
judge reproduces the same VerificationReport."""

import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-widget-calc"
SLUG = "widget-calc"
MODULE = "widget_calc"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def as_dict(report):
    if hasattr(report, "to_dict"):
        return report.to_dict()
    return dict(report)


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-' + criterion_id[3:],\n"
        "        'criterion_text': 'criterion text for ' + criterion_id,\n"
        "        'requirement_text': 'requirement text for ' + criterion_id,\n"
        "        'interface': 'add_pair(a, b) returns a + b',\n"
        "        'glossary': 'glossary',\n"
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
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n"
    )


def generated_test_source():
    return (
        "import " + MODULE + "\n"
        "\n"
        "\n"
        "def test_add_pair_sums():\n"
        "    assert " + MODULE + ".add_pair(2, 3) == 5\n"
        "    assert " + MODULE + ".add_pair(-1, 1) == 0\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget-calc\n"
        "title: Widget Calc\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget Calc\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Adds two numbers.\n",
    )
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "Widgets add numbers.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "add_pair(a, b) -> int\n"
        "```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-WCALC-001.md",
        "# R-WCALC-001\n"
        "\n"
        "**R-WCALC-001** - `add_pair(a, b)` MUST return `a + b`.\n",
    )
    write(
        comp / "requirements" / "R-WCALC-002.md",
        "# R-WCALC-002\n"
        "\n"
        "**R-WCALC-002** - The interface MUST be clearly documented.\n",
    )
    write(
        comp / "acceptance" / "AC-WCALC-001.md",
        "# AC-WCALC-001\n"
        "\n"
        "Covers: R-WCALC-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given two numbers 2 and 3\n"
        "When add_pair is called with them\n"
        "Then the result is 5\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-WCALC-002.md",
        "# AC-WCALC-002\n"
        "\n"
        "Covers: R-WCALC-002\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the component's interface\n"
        "When a reviewer reads it\n"
        "Then it is clearly documented\n"
        "```\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing.\n")

    write(
        repo_root / "gen" / SLUG / (MODULE + ".py"),
        "def add_pair(a, b):\n"
        "    return a + b\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def snapshot(root):
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            out[str(p.relative_to(root))] = p.read_bytes()
    return out


def test_verify_twice_gives_identical_reports(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    judge_log = log_dir / "judge.log"
    author_log = log_dir / "author.log"
    content = generated_test_source()

    def judge(bundle):
        with open(judge_log, "a", encoding="utf-8") as fh:
            fh.write(str(field(bundle, "criterion_id")) + "\n")
        return {"result": "pass", "rationale": "Consistently judged clear."}

    def test_author(bundle):
        criterion_id = field(bundle, "criterion_id")
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write(str(criterion_id) + "\n")
        name = "test_" + criterion_id.lower().replace("-", "_") + ".py"
        return {
            "component_id": COMPONENT_ID,
            "criterion_id": criterion_id,
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/" + SLUG + "/generated-test/" + name,
                "content": content,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    gen_before = snapshot(repo_root / "gen")
    specs_before = snapshot(repo_root / "specs")

    first = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, judge=judge, test_author=test_author
    )

    # Content is unchanged between the two runs.
    assert snapshot(repo_root / "gen") == gen_before
    assert snapshot(repo_root / "specs") == specs_before

    second = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, judge=judge, test_author=test_author
    )

    # Sanity: the fixture's criteria were actually verified, and the
    # judge ran on both runs.
    ids = sorted(field(c, "id") for c in field(first, "criteria"))
    assert ids == ["AC-WCALC-001", "AC-WCALC-002"]
    judge_calls = judge_log.read_text(encoding="utf-8").splitlines()
    assert judge_calls.count("AC-WCALC-002") >= 2

    first_dict = as_dict(first)
    second_dict = as_dict(second)

    # The two reports are identical, field by field and as JSON.
    assert first_dict == second_dict
    assert json.dumps(first_dict, sort_keys=True, default=str) == json.dumps(
        second_dict, sort_keys=True, default=str
    )
    for name in (
        "component_id",
        "criteria",
        "requirement_results",
        "interface_drift",
        "mutation_score",
        "mutation_error",
        "mutation_threshold",
        "mutation_mutants",
        "mutation_killed",
        "mutation_survivors",
        "assets",
        "drivers",
        "overall",
    ):
        assert field(first, name) == field(second, name), name