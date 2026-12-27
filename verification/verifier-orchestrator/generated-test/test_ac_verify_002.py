# hotdocs-criterion: sha256:e96f30f4f352d5a65b569f98fea5a8b481bc48dd80cb4c3f16347c5e5a853bfe
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
CRITERION_ID = "AC-QUX-001"
REQUIREMENT_ID = "R-QUX-001"

BUNDLE = {
    "component_id": COMPONENT_ID,
    "criterion_id": CRITERION_ID,
    "covers": REQUIREMENT_ID,
    "criterion_text": "Given the qux component\nWhen its test runs\nThen it writes a marker",
    "requirement_text": "**R-QUX-001** — The qux component MUST exist.",
    "interface": "# Library\n\nNo callables.",
    "glossary": "# Glossary\n\nFixture glossary.",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_line(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_fixture(repo_root, marker):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\nFixture glossary.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux-capability.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Fixture capability.\n",
    )
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Fixture component.\n",
    )
    write(
        comp / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**R-QUX-001** — The qux component MUST exist.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\nNo callables.\n",
    )
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the qux component\n"
        "When its test runs\n"
        "Then it writes a marker\n"
        "```\n",
    )

    # Code under test: an empty module (the test imports nothing from it).
    write(repo_root / "gen" / SLUG / "qux.py", "")

    # spec-bundle-assembler stand-in with a known bundle.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
    )

    # test-probe stand-in that always passes.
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

    # Current cached test: correct header, writes the marker and passes.
    # A write refused by a mutation sandbox is tolerated so the test still passes there.
    cached = (
        header_line(BUNDLE) + "\n"
        "from pathlib import Path\n"
        "\n"
        "MARKER = Path(" + repr(str(marker)) + ")\n"
        "\n"
        "\n"
        "def test_writes_marker():\n"
        "    try:\n"
        "        MARKER.write_text('ran\\n')\n"
        "    except OSError:\n"
        "        pass\n"
    )
    test_name = "test_" + CRITERION_ID.lower().replace("-", "_") + ".py"
    write(repo_root / "verification" / SLUG / "generated-test" / test_name, cached)


def test_cached_current_test_runs_and_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    marker = repo_root / "marker.txt"
    build_fixture(repo_root, marker)
    assert not marker.exists()

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root, test_author=None)

    assert marker.exists(), "the cached test did not run: no marker file was written"

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, "expected one entry for " + CRITERION_ID + ", got " + repr(criteria)
    assert field(matching[0], "result") == "pass", repr(matching[0])