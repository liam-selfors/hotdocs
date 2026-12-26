# hotdocs-criterion: sha256:2daa4950c23650088d870d809f1a85d99e70ad878ab2620631f78843ddd53412
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


HASHED_KEYS = ("criterion_text", "requirement_text", "interface", "glossary", "testing")

INTERFACE_TEXT = "# Library\n\n```\nqux() -> int\n```\n\n`qux()` returns 4."
GLOSSARY_TEXT = "# Glossary\n\n- **Qux** - a fixture term."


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
        {k: bundle[k] for k in HASHED_KEYS},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def acceptance_text(ac_id, r_id, then_text):
    return (
        "# " + ac_id + "\n\n"
        "Covers: " + r_id + "\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given comp-qux whose qux() returns 4\n"
        "When qux is called\n"
        "Then " + then_text + "\n"
        "```\n"
    )


def build_fixture(repo_root, log_path):
    specs = repo_root / "specs"
    comp = specs / "components" / "qux"

    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n\n"
        "# Qux\n\n"
        "## Purpose\n\n"
        "Returns four.\n",
    )
    write(
        specs / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n\n"
        "# Qux capability\n\n"
        "Qux returns four.\n",
    )
    write(specs / "glossary.md", GLOSSARY_TEXT + "\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")

    req1 = "# R-QUX-001\n\n**R-QUX-001** - qux() MUST return 4."
    req2 = "# R-QUX-002\n\n**R-QUX-002** - qux() MUST return 4 wherever it runs."
    write(comp / "requirements" / "R-QUX-001.md", req1 + "\n")
    write(comp / "requirements" / "R-QUX-002.md", req2 + "\n")

    ac1 = acceptance_text("AC-QUX-001", "R-QUX-001", "the result is 4")
    ac2 = acceptance_text("AC-QUX-002", "R-QUX-002", "the result is 4 and specs is found")
    write(comp / "acceptance" / "AC-QUX-001.md", ac1)
    write(comp / "acceptance" / "AC-QUX-002.md", ac2)

    bundles = {
        "AC-QUX-001": bundle_for("AC-QUX-001", "R-QUX-001", ac1, req1),
        "AC-QUX-002": bundle_for("AC-QUX-002", "R-QUX-002", ac2, req2),
    }

    # Code under test.
    write(repo_root / "gen" / "qux" / "qux.py", "def qux():\n    return 2 * 2\n")

    # spec-bundle-assembler stand-in.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLES = " + repr(bundles) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLES[criterion_id])\n",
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

    # Cached committed tests with correct headers.
    gt = repo_root / "verification" / "qux" / "generated-test"
    test1 = (
        header_for(bundles["AC-QUX-001"]) + "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four():\n"
        "    assert qux.qux() == 4\n"
    )
    test2 = (
        header_for(bundles["AC-QUX-002"]) + "\n"
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_where_am_i():\n"
        "    print(" + repr("WHERE-AM-I") + ")\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / " + repr("specs") + ").is_dir()\n"
    )
    write(gt / "test_ac_qux_001.py", test1)
    write(gt / "test_ac_qux_002.py", test2)
    return gt


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stub",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": {"category": "stub", "message": "stub author not expected"},
            "file": None,
        }

    return test_author


def test_ac_verify_027_test_failing_in_mutation_sandbox_is_test_origin(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    gt = build_fixture(repo_root, log_path)

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    criteria = {c["id"]: c for c in field(report, "criteria")}
    assert "AC-QUX-001" in criteria, criteria
    assert "AC-QUX-002" in criteria, criteria

    first = criteria["AC-QUX-001"]
    second = criteria["AC-QUX-002"]

    assert first["result"] == "pass", first

    assert second["result"] == "fail", second
    assert second["failure_origin"] == "test", second
    message = second["failure_detail"]["message"]
    assert message.startswith("test fails in the mutation sandbox: "), message
    assert "WHERE-AM-I" in message, message

    assert not (gt / "test_ac_qux_002.py").exists()

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") is not None