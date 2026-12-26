# hotdocs-criterion: sha256:898c443e74a1c54ebfc0aa08e3dbe8c36c19fb8eec9c94af995af7add23570d8
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": "AC-QUX-001",
    "covers": "R-QUX-001",
    "criterion_text": "Given a qux\nWhen it runs\nThen a marker is written",
    "requirement_text": "**R-QUX-001** - Qux MUST write a marker.",
    "interface": "# Library\n\nQux has no callables.",
    "glossary": "# Glossary",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


def header_line(bundle):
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
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - Qux MUST write a marker.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\nQux has no callables.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a qux\n"
        "When it runs\n"
        "Then a marker is written\n"
        "```\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")

    # Code under test: empty module, the test imports nothing from it.
    write(repo_root / "gen" / "qux" / "qux.py", "")

    # spec-bundle-assembler stand-in.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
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

    marker = repo_root / "marker.txt"
    cached = repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py"
    write(
        cached,
        header_line(BUNDLE) + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_marker():\n"
        "    try:\n"
        "        Path(" + repr(str(marker)) + ").write_text('ran\\n')\n"
        "    except OSError:\n"
        "        pass\n",
    )
    return marker


def test_cached_generated_test_runs_and_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    marker = build_fixture(repo_root)
    assert not marker.exists()

    report = verifier_orchestrator.verify("comp-qux", repo_root)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1, criteria
    criterion = matching[0]

    assert marker.exists()
    assert field(criterion, "result") == "pass", criterion