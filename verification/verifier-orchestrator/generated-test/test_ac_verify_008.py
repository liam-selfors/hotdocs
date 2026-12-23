# hotdocs-criterion: sha256:753e4d45adfb4fe4d05f5129588e572e46b4cb202bb04b40df3cb5d33444fd44
"""AC-VERIFY-008: re-running verify on unchanged content with a consistent
judge reproduces the same VerificationReport (R-VERIFY-008)."""

import dataclasses
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def report_dict(report):
    if hasattr(report, "to_dict"):
        return report.to_dict()
    if dataclasses.is_dataclass(report):
        return dataclasses.asdict(report)
    return dict(report)


def assembler_source(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "COVERS = {'AC-QUX-001': 'R-QUX-001', 'AC-QUX-002': 'R-QUX-002'}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(criterion_id + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, 'R-QUX-001'),\n"
        "        'criterion_text': 'criterion text for ' + criterion_id,\n"
        "        'requirement_text': 'requirement text',\n"
        "        'interface': 'interface text',\n"
        "        'glossary': 'glossary text',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source():
    return (
        "class _ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _ProbeReport()\n"
    )


GENERATED_TEST_SOURCE = (
    "def test_arithmetic_is_stable():\n"
    "    assert 1 + 1 == 2\n"
)


def build_fixture(repo_root):
    slug = "qux"
    comp = repo_root / "specs" / "components" / slug

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Qux** - a fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux-capability.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Fixture capability realized by comp-qux.\n",
    )
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component for verifying reproducibility.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `qux` exposes no callables.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - The module MUST import cleanly.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - The spec MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the qux module\n"
        "When it is imported\n"
        "Then no error is raised\n"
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
        "Given the qux spec\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )

    # Code under test: an empty flat module, so no mutation site exists.
    write(repo_root / "gen" / slug / "qux.py", "")

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(repo_root / "assembler.log"),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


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
        return {
            "component_id": "comp-qux",
            "criterion_id": "AC-QUX-001",
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": GENERATED_TEST_SOURCE,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author


def test_verify_twice_yields_identical_reports(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    judge_log = tmp_path / "judge.log"
    author_log = tmp_path / "author.log"
    judge = make_judge(judge_log)
    test_author = make_test_author(author_log)

    first = verifier_orchestrator.verify(
        "comp-qux", repo_root, judge=judge, test_author=test_author
    )
    second = verifier_orchestrator.verify(
        "comp-qux", repo_root, judge=judge, test_author=test_author
    )

    # The consistent judge was actually consulted on both runs.
    assert judge_log.is_file()
    assert len(judge_log.read_text(encoding="utf-8").splitlines()) >= 2

    first_dict = report_dict(first)
    second_dict = report_dict(second)

    # Sanity: the reports describe the fixture's criteria.
    ids = sorted(field(c, "id") for c in field(first, "criteria"))
    assert ids == ["AC-QUX-001", "AC-QUX-002"]

    assert first_dict == second_dict
    assert json.dumps(first_dict, sort_keys=True, default=str) == json.dumps(
        second_dict, sort_keys=True, default=str
    )
    assert field(first, "overall") == field(second, "overall")
    assert field(first, "criteria") == field(second, "criteria")
    assert field(first, "requirement_results") == field(
        second, "requirement_results"
    )