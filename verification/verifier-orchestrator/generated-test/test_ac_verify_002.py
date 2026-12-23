# hotdocs-criterion: sha256:9d09ba4fc026497704b94cd6782c34d02bd085701610cadb7f4c4196e369cd25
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
    "criterion_text": "Given a value 1\nWhen bar is called with it\nThen the result is 1",
    "requirement_text": "R-QUX-001 - bar(x) MUST return x.",
    "interface": "# Library\n\nbar(x)\n\nReturns x.",
    "glossary": "# Glossary\n\nNothing here.",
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
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return "# hotdocs-criterion: sha256:" + digest


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, marker):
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
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - `bar(x)` MUST return `x`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nbar(x)\n```\n\nReturns x.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a value 1\n"
        "When bar is called with it\n"
        "Then the result is 1\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "qux-cap.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")

    # Code under test.
    write(repo_root / "gen" / "qux" / "qux.py", "def bar(x):\n    return x\n")

    # spec-bundle-assembler stand-in.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(BUNDLE) + "\n"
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

    # Current cached test with the correct header; writes a marker and passes.
    cached = repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py"
    write(
        cached,
        header_line(BUNDLE) + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_marker():\n"
        "    Path(" + repr(str(marker)) + ").write_text('ran')\n"
        "    assert True\n",
    )
    return cached


def test_cached_generated_test_runs_and_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    marker = repo_root / "marker.txt"
    build_fixture(repo_root, marker)
    assert not marker.exists()

    report = verifier_orchestrator.verify("comp-qux", repo_root)

    assert marker.exists()
    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1
    assert field(matching[0], "result") == "pass"