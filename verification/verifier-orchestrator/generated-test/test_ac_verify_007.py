# hotdocs-criterion: sha256:30d8e025307723c3ca03cb3304320a34ba5b2b0586f62f657be28dce6dfefb19
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


SLUG = "qux"
COMPONENT_ID = "comp-qux"
CRITERIA = {
    "AC-QUX-001": ("R-QUX-001", "generated-test"),
    "AC-QUX-002": ("R-QUX-002", "llm-judge"),
}

INTERFACE_TEXT = "# Library\n\n```\nbar(x: int) -> int\n```\n\n`bar` returns `x + 1`.\n"
GLOSSARY_TEXT = "# Glossary\n\n- **Qux** - a fixture component.\n"

CACHED_TEST_BODY = (
    "import qux\n"
    "\n"
    "\n"
    "def test_bar_adds_one():\n"
    "    assert qux.bar(2) == 3\n"
    "    assert qux.bar(0) == 1\n"
    "    assert qux.bar(-5) == -4\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def bundle_for(criterion_id):
    covers, _kind = CRITERIA[criterion_id]
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": criterion_id,
        "covers": covers,
        "criterion_text": "Given x is 2\nWhen bar is invoked with 2\nThen it returns 3 for " + criterion_id,
        "requirement_text": "**" + covers + "** - bar MUST return x + 1.",
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Adds one to a number.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - bar MUST return x + 1.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - The interface MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x is 2\n"
        "When bar is invoked with 2\n"
        "Then it returns 3\n"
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
        "Given the qux interface\n"
        "When a reader reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "qux-cap.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Adds one.\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT)

    # The code under test.
    write(repo_root / "gen" / SLUG / "qux.py", "def bar(x):\n    return x + 1\n")

    # spec-bundle-assembler stand-in.
    bundles = {cid: bundle_for(cid) for cid in CRITERIA}
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "import copy\n"
        "\n"
        "BUNDLES = " + repr(bundles) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return copy.deepcopy(BUNDLES[criterion_id])\n",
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

    # A committed generated-test file with a correct header, so no model is needed.
    write(
        repo_root / "verification" / SLUG / "generated-test" / "test_ac_qux_001.py",
        header_for(bundles["AC-QUX-001"]) + "\n" + CACHED_TEST_BODY,
    )


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": CACHED_TEST_BODY,
            },
        }

    return test_author


def judge(bundle):
    return {"result": "pass", "rationale": "The interface is clear."}


def check_report_dict(d):
    assert isinstance(d, dict)
    assert d["component_id"] == COMPONENT_ID
    for key in ("criteria", "mutation_score", "interface_drift", "overall"):
        assert key in d, key

    criteria = d["criteria"]
    assert isinstance(criteria, list)
    ids = [c["id"] for c in criteria]
    assert sorted(ids) == sorted(CRITERIA), ids
    assert len(ids) == len(set(ids))
    for c in criteria:
        assert c["result"] in ("pass", "fail", "skipped")
        assert c["covers"] == CRITERIA[c["id"]][0]
        assert c["kind"] == CRITERIA[c["id"]][1]

    score = d["mutation_score"]
    assert score is None or (isinstance(score, (int, float)) and 0.0 <= score <= 1.0)
    assert isinstance(d["interface_drift"], bool)
    assert d["overall"] in ("pass", "fail")


def test_verify_returns_one_report_with_required_parts(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        COMPONENT_ID,
        repo_root,
        judge=judge,
        test_author=make_test_author(log_path),
    )

    # Exactly one report: a single object, not a collection of reports.
    assert report is not None
    assert not isinstance(report, (list, tuple, set))
    assert hasattr(report, "to_dict")

    criteria = field(report, "criteria")
    assert isinstance(criteria, list)
    assert sorted(c["id"] for c in criteria) == sorted(CRITERIA)
    for c in criteria:
        assert c["result"] in ("pass", "fail", "skipped")

    assert field(report, "overall") in ("pass", "fail")
    assert isinstance(field(report, "interface_drift"), bool)
    score = field(report, "mutation_score")
    assert score is None or isinstance(score, (int, float))

    d = report.to_dict()
    check_report_dict(d)
    assert d["overall"] == field(report, "overall")
    assert d["mutation_score"] == score
    assert d["interface_drift"] == field(report, "interface_drift")
    # The JSON form round-trips as one document.
    assert json.loads(json.dumps(d)) == d


def test_cli_json_prints_exactly_one_report(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    code = verifier_orchestrator.main(
        [COMPONENT_ID, "--repo-root", str(repo_root), "--format=json"]
    )
    out = capsys.readouterr().out

    # One JSON document and nothing else on stdout.
    d = json.loads(out)
    check_report_dict(d)
    assert code in (0, 1)
    assert code == (0 if d["overall"] == "pass" else 1)