# hotdocs-criterion: sha256:70702e9d30a8da1ef519c5db1fb071130031aef2309120ba40376a6b59c009ff
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CRITERION_TEXT = (
    "Given a value of 3\n"
    "When bar is called with it\n"
    "Then the result is 3\n"
)
REQUIREMENT_TEXT = "**R-QUX-001** — `bar(x)` MUST return `x` unchanged."
INTERFACE_TEXT = "# Library\n\n```\nbar(x)\n```\n\n`bar` returns its argument."


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Qux** — the fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "---\n"
        "# Qux capability\n\n"
        "The fixture capability that comp-qux realizes.\n",
    )
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "# Qux\n\n"
        "## Purpose\n\n"
        "A fixture component with one generated-test criterion.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n" + REQUIREMENT_TEXT + "\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n" + CRITERION_TEXT + "```\n",
    )

    # Code under test.
    write(repo_root / "gen" / "qux" / "qux.py", "def bar(x):\n    return x\n")

    # spec-bundle-assembler stand-in.
    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": "- **Qux** — the fixture component.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle) + "\n\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    b = dict(BUNDLE)\n"
        "    b['component_id'] = component_id\n"
        "    b['criterion_id'] = criterion_id\n"
        "    return b\n",
    )

    # test-probe stand-in: always ok, no findings.
    probe_log = repo_root / "probe.log"
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "LOG = " + repr(str(probe_log)) + "\n\n"
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('probe\\n')\n"
        "    return ProbeReport()\n",
    )
    return repo_root


def test_generated_test_without_cache_or_author_fails(tmp_path):
    repo_root = build_fixture(tmp_path / "repo")
    cached = (
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py"
    )
    assert not cached.exists()

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=None)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1
    entry = matching[0]
    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") != "skipped"
    assert field(entry, "result") == "fail"
    assert field(entry, "failure_origin") == "test"
    assert field(report, "overall") == "fail"

    as_dict = report.to_dict()
    json.dumps(as_dict)
    dict_entry = [c for c in as_dict["criteria"] if c["id"] == "AC-QUX-001"][0]
    assert dict_entry["result"] == "fail"
    assert dict_entry["failure_origin"] == "test"
    assert as_dict["overall"] == "fail"


def test_cli_exits_one_for_failed_generated_test(tmp_path, capsys):
    repo_root = build_fixture(tmp_path / "repo")

    code = verifier_orchestrator.main(
        ["comp-qux", "--repo-root=" + str(repo_root), "--format=json"]
    )
    out = capsys.readouterr().out

    assert code == 1
    data = json.loads(out)
    entry = [c for c in data["criteria"] if c["id"] == "AC-QUX-001"][0]
    assert entry["result"] == "fail"
    assert entry["failure_origin"] == "test"
    assert data["overall"] == "fail"