# hotdocs-criterion: sha256:fc52cc3f11247b3454cabe6e24a0654369b4bd0b024da269f38ade91fa69e055
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


SLUG = "qux"
COMPONENT_ID = "comp-qux"
AC1 = "AC-QUX-001"
AC2 = "AC-QUX-002"
PREFIX = "test fails in the mutation sandbox: "


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_for(criterion_id):
    covers = "R-QUX-" + criterion_id.split("-")[-1]
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": criterion_id,
        "covers": covers,
        "criterion_text": "Criterion text for " + criterion_id,
        "requirement_text": "Requirement text for " + covers,
        "interface": "qux() returns an int.",
        "glossary": "Glossary text.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(criterion_id):
    bundle = bundle_for(criterion_id)
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return "# hotdocs-criterion: sha256:" + digest + "\n"


def assembler_source():
    bundles = {AC1: bundle_for(AC1), AC2: bundle_for(AC2)}
    return (
        "BUNDLES = " + repr(bundles) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLES[criterion_id])\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': True, 'findings': []}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def acceptance_text(criterion_id, covers, then_text):
    return (
        "# " + criterion_id + "\n"
        "\n"
        "Covers: " + covers + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given comp-qux whose qux() returns 2 * 2\n"
        "When qux is called\n"
        "Then " + then_text + "\n"
        "```\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qa]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns four.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qa]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux returns four.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Qux** - a thing.\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - `qux()` MUST return 4.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - `qux()` MUST return 4 wherever it runs.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nqux() -> int\n```\n\n`qux()` returns an int.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        acceptance_text(AC1, "R-QUX-001", "the result is 4"),
    )
    write(
        comp / "acceptance" / "AC-QUX-002.md",
        acceptance_text(AC2, "R-QUX-002", "the result is 4 and specs/ is found"),
    )

    write(repo_root / "gen" / SLUG / "qux.py", "def qux():\n    return 2 * 2\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())

    gt = repo_root / "verification" / SLUG / "generated-test"
    first = gt / "test_ac_qux_001.py"
    second = gt / "test_ac_qux_002.py"
    write(
        first,
        header_for(AC1)
        + "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four():\n"
        "    assert qux.qux() == 4\n",
    )
    write(
        second,
        header_for(AC2)
        + "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four_here():\n"
        "    assert qux.qux() == 4\n"
        "    print(\"WHERE-AM-I\")\n"
        "    assert (Path.cwd() / \"specs\").is_dir(), \"WHERE-AM-I\"\n",
    )
    return first, second


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v0",
            "cache_hit": False,
            "model_call_error": {"category": "environment", "message": "stand-in author"},
            "file": None,
        }

    return test_author


def test_faulty_test_in_mutation_sandbox_is_failed_as_test_and_discarded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    first, second = build_fixture(repo_root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, test_author=make_test_author(log_path)
    )

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    assert AC1 in criteria and AC2 in criteria

    c1 = criteria[AC1]
    assert field(c1, "result") == "pass", c1

    c2 = criteria[AC2]
    assert field(c2, "result") == "fail", c2
    assert field(c2, "failure_origin") == "test", c2
    detail = field(c2, "failure_detail")
    message = field(detail, "message")
    assert isinstance(message, str)
    assert message.startswith(PREFIX), message
    assert "WHERE-AM-I" in message, message

    assert not second.exists(), "faulty committed test was not discarded"
    assert first.exists(), "sound committed test must be kept"

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") is not None