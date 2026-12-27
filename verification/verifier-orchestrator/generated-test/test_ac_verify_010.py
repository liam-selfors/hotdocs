# hotdocs-criterion: sha256:58119570893232d254eec1c9534db270b711d5353d7312c78bde541a5bfc1803
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CRITERION_TEXT = (
    "Given a qux value of 1\n"
    "When qux_value is called\n"
    "Then it returns 1"
)
REQUIREMENT_TEXT = "**R-QUX-001** - qux_value MUST return 1."
INTERFACE_TEXT = "# Library\n\nThe qux module exposes nothing documented."


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(" + repr(bundle) + ")\n"
    )


def probe_source(log_path):
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write('probe\\n')\n"
        "    return _Report()\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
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
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n" + REQUIREMENT_TEXT + "\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n" + CRITERION_TEXT + "\n```\n",
    )
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        repo_root / "specs" / "product" / "qux-cap.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    log_path = repo_root / "probe.log"
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source(log_path))
    return log_path


def find_criterion(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matches) == 1, criteria
    return matches[0]


def test_generated_test_without_cache_or_author_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    cached = repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py"
    assert not cached.exists()

    report = verifier_orchestrator.verify("comp-qux", repo_root)

    criterion = find_criterion(report)
    assert field(criterion, "kind") == "generated-test"
    assert field(criterion, "result") == "fail"
    assert field(criterion, "result") != "skipped"
    assert field(criterion, "failure_origin") == "test"
    assert field(report, "overall") == "fail"

    as_dict = report.to_dict()
    assert as_dict["overall"] == "fail"
    dict_criterion = [c for c in as_dict["criteria"] if c["id"] == "AC-QUX-001"][0]
    assert dict_criterion["result"] == "fail"
    assert dict_criterion["failure_origin"] == "test"
    assert "test_authoring" not in dict_criterion or dict_criterion["test_authoring"] is None


def test_cli_reports_fail_for_unauthored_generated_test(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    code = verifier_orchestrator.main(
        ["comp-qux", "--repo-root=" + str(repo_root), "--format=json"]
    )
    out = capsys.readouterr().out

    assert code == 1
    data = json.loads(out)
    assert data["overall"] == "fail"
    dict_criterion = [c for c in data["criteria"] if c["id"] == "AC-QUX-001"][0]
    assert dict_criterion["result"] == "fail"
    assert dict_criterion["failure_origin"] == "test"