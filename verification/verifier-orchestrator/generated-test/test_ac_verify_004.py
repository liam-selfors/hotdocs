# hotdocs-criterion: sha256:1c9c2283c2f07f01df306b6fd2e411123025a621e2a6b16969e7dc102e13e515
import json
from pathlib import Path

import verifier_orchestrator


FENCE = "`" * 3


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ASSEMBLER_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    root = Path(repo_root)\n"
    "    comp = root / 'specs' / 'components' / 'qux'\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-QUX-001',\n"
    "        'criterion_text': (comp / 'acceptance' / 'AC-QUX-001.md').read_text(),\n"
    "        'requirement_text': (comp / 'requirements' / 'R-QUX-001.md').read_text(),\n"
    "        'interface': (comp / 'interface' / 'library.md').read_text(),\n"
    "        'glossary': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
)

PROBE_SOURCE = (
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

PASSING_TEST_SOURCE = (
    "def test_qux_ok():\n"
    "    assert True\n"
)


def build_fixture(repo_root, module_source):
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
        "A fixture component for interface drift.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - This component MUST provide run.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given a qux module\n"
        "When run is called\n"
        "Then it returns\n"
        + FENCE + "\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        + FENCE + "\n"
        "run(a, b)\n"
        "stop(x)\n"
        + FENCE + "\n"
        "\n"
        "An example, never documentation:\n"
        "\n"
        + FENCE + "python\n"
        "ignored(z)\n"
        + FENCE + "\n",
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
        "A capability for the qux fixture.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "qux" / "qux.py", module_source)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)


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
                "content": PASSING_TEST_SOURCE,
            },
        }

    return test_author


def as_dict(report):
    if isinstance(report, dict):
        return report
    return report.to_dict()


def test_interface_mismatch_is_drift_and_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    # run has the wrong parameter list, stop is missing, extra is undocumented.
    module_source = (
        "def run(a):\n"
        "    pass\n"
        "\n"
        "\n"
        "def extra():\n"
        "    pass\n"
    )
    build_fixture(repo_root, module_source)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    assert field(report, "interface_drift") is True
    assert field(report, "overall") == "fail"
    findings = list(field(report, "interface_drift_findings"))
    assert findings == [
        "run(a, b) is documented, but gen/qux/qux.py defines run(a)",
        "stop(x) is documented, but gen/qux/qux.py does not define it",
    ]

    data = json.loads(json.dumps(as_dict(report)))
    assert data["interface_drift"] is True
    assert data["overall"] == "fail"
    assert data["interface_drift_findings"] == findings


def test_matching_interface_is_not_drift(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    module_source = (
        "def run(a, b):\n"
        "    pass\n"
        "\n"
        "\n"
        "def stop(x):\n"
        "    pass\n"
        "\n"
        "\n"
        "def extra():\n"
        "    pass\n"
    )
    build_fixture(repo_root, module_source)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []