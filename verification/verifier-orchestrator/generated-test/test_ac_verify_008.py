# hotdocs-criterion: sha256:3ec588d7b57f4d2da839b7fca319c39345c685a673d6aaf08e9e028de7332e5c
import json
from pathlib import Path

import verifier_orchestrator


SLUG = "fix-thing"
COMPONENT_ID = "comp-" + SLUG
MODULE = "fix_thing"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def report_as_dict(report):
    if isinstance(report, dict):
        return report
    return report.to_dict()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    bundles = {
        "AC-FIX-001": {
            "component_id": COMPONENT_ID,
            "criterion_id": "AC-FIX-001",
            "covers": "R-FIX-001",
            "criterion_text": "Given a value\nWhen it is described\nThen the description is clear",
            "requirement_text": "R-FIX-001: The description of double MUST be clear.",
            "interface": "double(x: int) -> int",
            "glossary": "Glossary text.",
            "dependency_interfaces": {},
            "testing": "",
        },
        "AC-FIX-002": {
            "component_id": COMPONENT_ID,
            "criterion_id": "AC-FIX-002",
            "covers": "R-FIX-002",
            "criterion_text": "Given an integer 2\nWhen double is called\nThen it returns 4",
            "requirement_text": "R-FIX-002: double(x) MUST return x times two.",
            "interface": "double(x: int) -> int",
            "glossary": "Glossary text.",
            "dependency_interfaces": {},
            "testing": "",
        },
    }
    return (
        "BUNDLES = " + repr(bundles) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLES[criterion_id])\n"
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
        "import " + MODULE + "\n"
        "\n"
        "\n"
        "def test_double_values():\n"
        "    assert " + MODULE + ".double(2) == 4\n"
        "    assert " + MODULE + ".double(-3) == -6\n"
        "    assert " + MODULE + ".double(0) == 0\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Fix thing\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "realizes: [P-FIX]\n"
        "---\n"
        "\n"
        "# Fix thing\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Doubles integers.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\ndouble(x: int) -> int\n```\n",
    )
    write(
        comp / "requirements" / "R-FIX-001.md",
        "# R-FIX-001\n\n**R-FIX-001** — The description of `double` MUST be clear.\n",
    )
    write(
        comp / "requirements" / "R-FIX-002.md",
        "# R-FIX-002\n\n**R-FIX-002** — `double(x)` MUST return `x` times two.\n",
    )
    write(
        comp / "acceptance" / "AC-FIX-001.md",
        "# AC-FIX-001\n\n"
        "Covers: R-FIX-001\n"
        "Kind: llm-judge\n\n"
        "```gherkin\n"
        "Given the interface of double\n"
        "When a reader reads it\n"
        "Then the description is clear\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-FIX-002.md",
        "# AC-FIX-002\n\n"
        "Covers: R-FIX-002\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given an integer 2\n"
        "When double is called with it\n"
        "Then it returns 4\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "fix.md",
        "---\n"
        "id: P-FIX\n"
        "title: Fix capability\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# P-FIX\n"
        "\n"
        "Doubling integers.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nGlossary text.\n")
    write(
        repo_root / "gen" / SLUG / (MODULE + ".py"),
        "def double(x):\n    return x * 2\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_judge(log_path):
    def judge(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("judge\n")
        return {"result": "pass", "rationale": "The description is clear."}

    return judge


def make_test_author(log_path):
    content = authored_test_source()

    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("author\n")
        criterion_id = bundle["criterion_id"] if isinstance(bundle, dict) else getattr(bundle, "criterion_id")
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

    return test_author


def test_verify_twice_gives_identical_reports(tmp_path):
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

    first_dict = report_as_dict(first)
    second_dict = report_as_dict(second)

    # The fixture's criteria were actually verified, so the comparison is not vacuous.
    ids = sorted(field(c, "id") for c in field(first, "criteria"))
    assert ids == ["AC-FIX-001", "AC-FIX-002"]
    assert field(first, "component_id") == COMPONENT_ID

    # Then the two VerificationReports are identical.
    assert json.dumps(first_dict, sort_keys=True, default=str) == json.dumps(
        second_dict, sort_keys=True, default=str
    )
    assert first_dict == second_dict
    assert field(first, "overall") == field(second, "overall")
    assert field(first, "criteria") == field(second, "criteria")
    assert field(first, "requirement_results") == field(second, "requirement_results")