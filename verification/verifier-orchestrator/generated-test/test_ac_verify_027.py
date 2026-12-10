# hotdocs-criterion: sha256:9ac367bfc5d37fc6194469a5dfcc37c94fd71d8e731c7028cb1b3b396317d907
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"

CRITERION_TEXTS = {
    "AC-QUX-001": (
        "Given comp-qux\n"
        "When qux is invoked\n"
        "Then it returns 4\n"
    ),
    "AC-QUX-002": (
        "Given comp-qux and a specs directory\n"
        "When qux is invoked\n"
        "Then it returns 4 and the specs directory exists\n"
    ),
}

REQUIREMENT_TEXTS = {
    "AC-QUX-001": "R-QUX-001 qux() MUST return 4.",
    "AC-QUX-002": "R-QUX-002 qux() MUST return 4 beside a specs directory.",
}

COVERS = {
    "AC-QUX-001": "R-QUX-001",
    "AC-QUX-002": "R-QUX-002",
}

INTERFACE_TEXT = "# Library\n\n```\nqux() -> int\n```\n"
GLOSSARY_TEXT = "# Glossary\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def bundle_for(criterion_id):
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": criterion_id,
        "covers": COVERS[criterion_id],
        "criterion_text": CRITERION_TEXTS[criterion_id],
        "requirement_text": REQUIREMENT_TEXTS[criterion_id],
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": "",
    }


def header_for(criterion_id):
    bundle = bundle_for(criterion_id)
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
    comp_dir = repo_root / "specs" / "components" / SLUG

    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT)

    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux computes a value.\n",
    )

    write(
        comp_dir / "component.md",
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
        "Computes qux.\n",
    )

    write(comp_dir / "interface" / "library.md", INTERFACE_TEXT)

    write(
        comp_dir / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — qux() MUST return 4.\n",
    )
    write(
        comp_dir / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** — qux() MUST return 4 beside a specs directory.\n",
    )

    write(
        comp_dir / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        + CRITERION_TEXTS["AC-QUX-001"]
        + "```\n",
    )
    write(
        comp_dir / "acceptance" / "AC-QUX-002.md",
        "# AC-QUX-002\n"
        "\n"
        "Covers: R-QUX-002\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        + CRITERION_TEXTS["AC-QUX-002"]
        + "```\n",
    )

    # Code under test.
    write(
        repo_root / "gen" / SLUG / "qux.py",
        "def qux():\n"
        "    return 2 * 2\n",
    )

    # spec-bundle-assembler stand-in.
    bundles = {cid: bundle_for(cid) for cid in CRITERION_TEXTS}
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "import copy\n"
        "\n"
        "BUNDLES = " + repr(bundles) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return copy.deepcopy(BUNDLES[criterion_id])\n",
    )

    # test-probe stand-in: every test is sound.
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
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n",
    )

    # Current cached tests with correct headers.
    gt_dir = repo_root / "verification" / SLUG / "generated-test"
    write(
        gt_dir / "test_ac_qux_001.py",
        header_for("AC-QUX-001") + "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four():\n"
        "    assert qux.qux() == 4\n",
    )
    write(
        gt_dir / "test_ac_qux_002.py",
        header_for("AC-QUX-002") + "\n"
        "from pathlib import Path\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_returns_four_beside_specs():\n"
        "    assert qux.qux() == 4\n"
        "    assert (Path.cwd() / \"specs\").is_dir()\n",
    )


def test_ac_verify_027(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    second_file = repo_root / "verification" / SLUG / "generated-test" / "test_ac_qux_002.py"
    assert second_file.is_file()

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    assert set(criteria) >= {"AC-QUX-001", "AC-QUX-002"}

    first = criteria["AC-QUX-001"]
    assert field(first, "result") == "pass"

    second = criteria["AC-QUX-002"]
    assert field(second, "result") == "fail"
    assert field(second, "failure_origin") == "test"
    detail = field(second, "failure_detail")
    assert field(detail, "message") == "test fails in the mutation sandbox"

    assert not second_file.exists()

    assert field(report, "mutation_error") is None
    assert field(report, "mutation_score") is not None