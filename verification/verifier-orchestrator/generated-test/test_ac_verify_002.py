# hotdocs-criterion: sha256:a989ead24dd5d92b6b80cfa43fa5e939cdde7d7aa1711e1cb0856b2d7a8b985f
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
CRITERION_ID = "AC-QUX-001"

BUNDLE_VALUES = {
    "criterion_text": "Given a qux fixture\nWhen it runs\nThen it passes",
    "requirement_text": "R-QUX-001 - The qux component MUST exist.",
    "interface": "Qux interface text.",
    "glossary": "Qux glossary text.",
    "testing": "",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_line():
    payload = json.dumps(
        {k: BUNDLE_VALUES[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr("R-QUX-001") + ",\n"
        "        'criterion_text': " + repr(BUNDLE_VALUES["criterion_text"]) + ",\n"
        "        'requirement_text': " + repr(BUNDLE_VALUES["requirement_text"]) + ",\n"
        "        'interface': " + repr(BUNDLE_VALUES["interface"]) + ",\n"
        "        'glossary': " + repr(BUNDLE_VALUES["glossary"]) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(BUNDLE_VALUES["testing"]) + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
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


def cached_test_source(marker):
    return (
        header_line() + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_marker():\n"
        "    Path(" + repr(str(marker)) + ").write_text('ran')\n"
        "    assert True\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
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
        "A fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - The qux component MUST exist.\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\nNo callables are documented.\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a qux fixture\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n",
    )
    write(repo_root / "gen" / SLUG / "qux.py", "")
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    marker = repo_root / "marker.txt"
    write(
        repo_root / "verification" / SLUG / "generated-test" / "test_ac_qux_001.py",
        cached_test_source(marker),
    )
    return marker


def test_cached_current_generated_test_runs_and_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    marker = build_fixture(repo_root)
    assert not marker.exists()

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    assert marker.exists(), "the cached generated test did not run"
    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, criteria
    entry = matching[0]
    assert field(entry, "result") == "pass", entry