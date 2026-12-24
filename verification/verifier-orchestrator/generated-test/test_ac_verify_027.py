# hotdocs-criterion: sha256:eb19b431eff87f3af7f5963400aa825c9af6c676d86261a91f58a9e7ac22f850
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"

REQUIREMENT_TEXT = "R-QUX-001 qux returns four."
INTERFACE_TEXT = "# Library\n\n```\nqux() -> int\n```\n"
GLOSSARY_TEXT = "# Glossary\n"
TESTING_TEXT = ""

COVERS = {"AC-QUX-001": "R-QUX-001", "AC-QUX-002": "R-QUX-002"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def criterion_text_for(criterion_id):
    return "criterion " + criterion_id


def header_for(criterion_id):
    bundle = {
        "criterion_text": criterion_text_for(criterion_id),
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "testing": TESTING_TEXT,
    }
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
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
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT)
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - qux() MUST return 4.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - qux() MUST return 4 from the repository root.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n\nCovers: R-QUX-001\nKind: generated-test\n\n"
        "```gherkin\n"
        "Given comp-qux\n"
        "When qux is called\n"
        "Then it returns 4\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-002.md",
        "# AC-QUX-002\n\nCovers: R-QUX-002\nKind: generated-test\n\n"
        "```gherkin\n"
        "Given comp-qux in a repository with specs\n"
        "When qux is called\n"
        "Then it returns 4\n"
        "```\n",
    )

    write(repo_root / "gen" / SLUG / "qux.py", "def qux():\n    return 2 * 2\n")

    assembler_source = (
        "COVERS = " + repr(COVERS) + "\n"
        "REQUIREMENT_TEXT = " + repr(REQUIREMENT_TEXT) + "\n"
        "INTERFACE_TEXT = " + repr(INTERFACE_TEXT) + "\n"
        "GLOSSARY_TEXT = " + repr(GLOSSARY_TEXT) + "\n"
        "TESTING_TEXT = " + repr(TESTING_TEXT) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, 'R-QUX-001'),\n"
        "        'criterion_text': 'criterion ' + criterion_id,\n"
        "        'requirement_text': REQUIREMENT_TEXT,\n"
        "        'interface': INTERFACE_TEXT,\n"
        "        'glossary': GLOSSARY_TEXT,\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': TESTING_TEXT,\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source)

    probe_source = (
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
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source)

    tests_dir = repo_root / "verification" / SLUG / "generated-test"
    first = tests_dir / "test_ac_qux_001.py"
    second = tests_dir / "test_ac_qux_002.py"
    write(
        first,
        header_for("AC-QUX-001") + "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four():\n"
        "    assert qux.qux() == 4\n",
    )
    write(
        second,
        header_for("AC-QUX-002") + "\n"
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four_in_repo():\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / " + repr("specs") + ").is_dir()\n",
    )
    return first, second


def test_ac_verify_027_test_failing_in_mutation_sandbox_is_test_origin(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    first, second = build_fixture(repo_root)
    assert first.is_file() and second.is_file()

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    criteria = {c["id"]: c for c in field(report, "criteria")}
    assert "AC-QUX-001" in criteria, criteria
    assert "AC-QUX-002" in criteria, criteria

    c1 = criteria["AC-QUX-001"]
    assert c1["result"] == "pass", c1

    c2 = criteria["AC-QUX-002"]
    assert c2["result"] == "fail", c2
    assert c2["failure_origin"] == "test", c2
    detail = c2["failure_detail"]
    assert field(detail, "message") == "test fails in the mutation sandbox", c2
    assert not second.exists()

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") is not None