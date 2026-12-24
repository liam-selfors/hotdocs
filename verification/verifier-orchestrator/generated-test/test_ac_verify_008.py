# hotdocs-criterion: sha256:f97df8860590c862b4ed00c4e41629958657921b3dd29c22b817c7dee3b8871f
import json
from pathlib import Path

import verifier_orchestrator


SLUG = "qux-widget"
COMPONENT_ID = "comp-" + SLUG
MODULE_NAME = "qux_widget"

GENERATED_TEST_SOURCE = (
    "def test_constant_sum():\n"
    "    assert 1 + 1 == 2\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def criterion_file(criterion_id, covers, kind, steps):
    return (
        "# " + criterion_id + "\n"
        "\n"
        "Covers: " + covers + "\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        + steps +
        "```\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\nNo terms.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Users get a qux widget.\n",
    )
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Qux widget\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component for verifying reproducibility.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - Arithmetic MUST hold.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n"
        "\n"
        "**R-QUX-002** - The spec MUST be clear.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "The module is `qux_widget`; it exposes no callables.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        criterion_file(
            "AC-QUX-001",
            "R-QUX-001",
            "generated-test",
            "Given two ones\n"
            "When they are added\n"
            "Then the sum is two\n",
        ),
    )
    write(
        comp / "acceptance" / "AC-QUX-002.md",
        criterion_file(
            "AC-QUX-002",
            "R-QUX-002",
            "llm-judge",
            "Given the qux widget spec\n"
            "When a reader reads it\n"
            "Then it is clear\n",
        ),
    )

    # The code under test: empty, so there is no mutation site.
    write(repo_root / "gen" / SLUG / (MODULE_NAME + ".py"), "")

    # spec-bundle-assembler stand-in.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr("R-QUX-") + " + criterion_id.split('-')[-1],\n"
        "        'criterion_text': " + repr("Given two ones When they are added Then the sum is two") + ",\n"
        "        'requirement_text': " + repr("Arithmetic MUST hold.") + ",\n"
        "        'interface': " + repr("The module is qux_widget; it exposes no callables.") + ",\n"
        "        'glossary': " + repr("No terms.") + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )

    # test-probe stand-in: always ok, no findings.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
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


def make_judge(log_path):
    def judge(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("judge\n")
        return {"result": "pass", "rationale": "The spec is clear."}

    return judge


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("author\n")
        criterion_id = bundle["criterion_id"] if isinstance(bundle, dict) else getattr(bundle, "criterion_id")
        return {
            "component_id": COMPONENT_ID,
            "criterion_id": criterion_id,
            "model": "stand-in-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/" + SLUG + "/generated-test/test_ac_qux_001.py",
                "content": GENERATED_TEST_SOURCE,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author


def report_dict(report):
    if hasattr(report, "to_dict"):
        return report.to_dict()
    import dataclasses
    return dataclasses.asdict(report)


def test_two_verify_runs_produce_identical_reports(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    log_path = tmp_path / "calls.log"
    judge = make_judge(log_path)
    test_author = make_test_author(log_path)

    first = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, judge=judge, test_author=test_author
    )
    second = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, judge=judge, test_author=test_author
    )

    first_dict = report_dict(first)
    second_dict = report_dict(second)

    # Sanity: both runs actually verified the fixture's two criteria.
    first_ids = sorted(field(c, "id") for c in field(first, "criteria"))
    assert first_ids == ["AC-QUX-001", "AC-QUX-002"]
    assert field(first, "component_id") == COMPONENT_ID

    # The Then clause: the two VerificationReports are identical.
    assert first_dict == second_dict
    assert json.dumps(first_dict, sort_keys=True, default=str) == json.dumps(
        second_dict, sort_keys=True, default=str
    )
    assert field(first, "overall") == field(second, "overall")
    assert field(first, "criteria") == field(second, "criteria")
    assert field(first, "requirement_results") == field(second, "requirement_results")