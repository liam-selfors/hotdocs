# hotdocs-criterion: sha256:0c3c8e70ccefdfbe4e646d0ce7187a8c5056c84bf8b0823ec6ba2c216aeec294
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def report_dict(report):
    if isinstance(report, dict):
        return report
    return report.to_dict()


GLOSSARY_TEXT = "# Glossary\n\n- **Widget** - a thing.\n"

INTERFACE_TEXT = "# Library\n\n```\nbar(x: int) -> int\n```\n\n`bar` returns `x` plus one.\n"

REQ_1_TEXT = "# R-QUX-001\n\n**R-QUX-001** - `bar(x)` MUST return `x + 1`.\n"
REQ_2_TEXT = "# R-QUX-002\n\n**R-QUX-002** - The interface MUST be clear.\n"

AC_1_TEXT = (
    "# AC-QUX-001\n\n"
    "Covers: R-QUX-001\n"
    "Kind: generated-test\n\n"
    "```gherkin\n"
    "Given an integer 1\n"
    "When bar is called with it\n"
    "Then the result is 2\n"
    "```\n"
)

AC_2_TEXT = (
    "# AC-QUX-002\n\n"
    "Covers: R-QUX-002\n"
    "Kind: llm-judge\n\n"
    "```gherkin\n"
    "Given the interface of comp-qux\n"
    "When a reader reads it\n"
    "Then it is clear\n"
    "```\n"
)


def bundle_for(criterion_id, covers, criterion_text, requirement_text):
    return {
        "component_id": "comp-qux",
        "criterion_id": criterion_id,
        "covers": covers,
        "criterion_text": criterion_text,
        "requirement_text": requirement_text,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


TEST_BODY = (
    "import qux\n"
    "\n"
    "\n"
    "def test_bar_adds_one():\n"
    "    assert qux.bar(1) == 2\n"
    "    assert qux.bar(5) == 6\n"
)


def build_fixture(repo_root):
    bundles = {
        "AC-QUX-001": bundle_for("AC-QUX-001", "R-QUX-001", AC_1_TEXT, REQ_1_TEXT),
        "AC-QUX-002": bundle_for("AC-QUX-002", "R-QUX-002", AC_2_TEXT, REQ_2_TEXT),
    }

    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT)
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n\n"
        "# Qux capability\n\n"
        "Adds one.\n",
    )
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n\n"
        "# Qux\n\n"
        "## Purpose\n\n"
        "Adds one to a number.\n",
    )
    write(comp / "constraints.md", "No constraints.\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    write(comp / "requirements" / "R-QUX-001.md", REQ_1_TEXT)
    write(comp / "requirements" / "R-QUX-002.md", REQ_2_TEXT)
    write(comp / "acceptance" / "AC-QUX-001.md", AC_1_TEXT)
    write(comp / "acceptance" / "AC-QUX-002.md", AC_2_TEXT)

    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def bar(x):\n"
        "    return x + 1\n",
    )

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLES = " + repr(bundles) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLES[criterion_id])\n",
    )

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

    test_content = header_for(bundles["AC-QUX-001"]) + "\n" + TEST_BODY
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        test_content,
    )
    return test_content


def make_judge(log_path):
    def judge(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("judge\n")
        return {"result": "pass", "rationale": "The interface is clear."}

    return judge


def make_test_author(log_path, content):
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
    test_content = build_fixture(repo_root)

    judge_log = tmp_path / "judge.log"
    author_log = tmp_path / "author.log"
    judge = make_judge(judge_log)
    test_author = make_test_author(author_log, test_content)

    first = verifier_orchestrator.verify("comp-qux", repo_root, judge=judge, test_author=test_author)
    judge_calls_after_first = (
        judge_log.read_text(encoding="utf-8").count("judge\n") if judge_log.exists() else 0
    )

    second = verifier_orchestrator.verify("comp-qux", repo_root, judge=judge, test_author=test_author)
    judge_calls_after_second = (
        judge_log.read_text(encoding="utf-8").count("judge\n") if judge_log.exists() else 0
    )

    # The consistent judge was consulted on each run.
    assert judge_calls_after_first >= 1
    assert judge_calls_after_second > judge_calls_after_first

    first_dict = report_dict(first)
    second_dict = report_dict(second)

    assert field(first, "component_id") == "comp-qux"
    assert first_dict == second_dict
    assert json.dumps(first_dict, sort_keys=True, default=str) == json.dumps(
        second_dict, sort_keys=True, default=str
    )

    assert field(first, "overall") == field(second, "overall")
    assert field(first, "criteria") == field(second, "criteria")
    assert field(first, "requirement_results") == field(second, "requirement_results")
    assert field(first, "mutation_score") == field(second, "mutation_score")
    assert field(first, "interface_drift") == field(second, "interface_drift")
    assert field(first, "interface_drift_findings") == field(second, "interface_drift_findings")
    assert field(first, "assets") == field(second, "assets")
    assert field(first, "containment") == field(second, "containment")

    ids = sorted(field(c, "id") for c in field(first, "criteria"))
    assert ids == ["AC-QUX-001", "AC-QUX-002"]