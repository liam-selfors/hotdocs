# hotdocs-criterion: sha256:c35f19e13ca8586d765449b899b84abe2c9a969fd386ef56887cd9425e14b075
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "`" * 3

INTERFACE_TEXT = "# Library\n\n" + FENCE + "\nqux() -> int\n" + FENCE + "\n"
GLOSSARY_TEXT = "# Glossary\n\nNothing special."
TESTING_TEXT = ""


def criterion_text(cid, rid, then_line):
    return (
        "# " + cid + "\n\n"
        "Covers: " + rid + "\n"
        "Kind: generated-test\n\n"
        + FENCE + "gherkin\n"
        "Given comp-qux whose qux returns 2 * 2\n"
        "When qux is called\n"
        "Then " + then_line + "\n"
        + FENCE + "\n"
    )


def requirement_text(rid, body):
    return "# " + rid + "\n\n**" + rid + "** — " + body + "\n"


CRITERIA = {
    "AC-QUX-001": {
        "covers": "R-QUX-001",
        "criterion_text": criterion_text("AC-QUX-001", "R-QUX-001", "it returns 4"),
        "requirement_text": requirement_text("R-QUX-001", "qux() MUST return 4."),
    },
    "AC-QUX-002": {
        "covers": "R-QUX-002",
        "criterion_text": criterion_text(
            "AC-QUX-002", "R-QUX-002", "it returns 4 and a specs directory is present"
        ),
        "requirement_text": requirement_text(
            "R-QUX-002", "qux() MUST return 4 when run from the repository root."
        ),
    },
}


def bundle_for(cid):
    entry = CRITERIA[cid]
    return {
        "component_id": "comp-qux",
        "criterion_id": cid,
        "covers": entry["covers"],
        "criterion_text": entry["criterion_text"],
        "requirement_text": entry["requirement_text"],
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": TESTING_TEXT,
    }


def header_for(cid):
    bundle = bundle_for(cid)
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "realizes: [P-QUX]\n"
        "depends_on: []\n"
        "---\n\n"
        "# Qux\n\n"
        "## Purpose\n\n"
        "Computes qux.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n\n"
        "# P-QUX\n\n"
        "Qux capability.\n",
    )
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    for cid, entry in CRITERIA.items():
        rid = entry["covers"]
        write(comp / "requirements" / (rid + ".md"), entry["requirement_text"])
        write(comp / "acceptance" / (cid + ".md"), entry["criterion_text"])

    # Code under test.
    write(repo_root / "gen" / "qux" / "qux.py", "def qux():\n    return 2 * 2\n")

    # spec-bundle-assembler stand-in.
    bundles = {cid: bundle_for(cid) for cid in CRITERIA}
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLES = " + repr(bundles) + "\n\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLES[criterion_id])\n",
    )

    # test-probe stand-in: always ok.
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

    # Current cached tests with correct headers.
    gt = repo_root / "verification" / "qux" / "generated-test"
    write(
        gt / "test_ac_qux_001.py",
        header_for("AC-QUX-001") + "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four():\n"
        "    assert qux.qux() == 4\n",
    )
    write(
        gt / "test_ac_qux_002.py",
        header_for("AC-QUX-002") + "\n"
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four_with_specs():\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / 'specs').is_dir()\n",
    )
    return gt


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": {"category": "unavailable", "message": "stand-in author not expected"},
            "file": None,
        }

    return test_author


def test_ac_verify_027_faulty_test_in_mutation_sandbox(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    gt = build_fixture(repo_root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    assert set(criteria) >= {"AC-QUX-001", "AC-QUX-002"}

    first = criteria["AC-QUX-001"]
    assert field(first, "result") == "pass"

    second = criteria["AC-QUX-002"]
    assert field(second, "result") == "fail"
    assert field(second, "failure_origin") == "test"
    detail = field(second, "failure_detail")
    assert field(detail, "message") == "test fails in the mutation sandbox"
    assert not (gt / "test_ac_qux_002.py").exists()

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") is not None