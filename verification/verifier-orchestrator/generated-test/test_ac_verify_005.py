# hotdocs-criterion: sha256:3386ac04b1db2ee332ff5fe076405cffa5f2295c950bd1a7f301f510cc54e08d
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


GEN_CRITERION = (
    "# AC-QUX-001\n"
    "\n"
    "Covers: R-QUX-001\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given the qux module\n"
    "When it is imported\n"
    "Then nothing fails\n"
    "```\n"
)

JUDGE_CRITERION = (
    "# AC-QUX-002\n"
    "\n"
    "Covers: R-QUX-002\n"
    "Kind: llm-judge\n"
    "\n"
    "```gherkin\n"
    "Given the qux spec\n"
    "When a reviewer reads it\n"
    "Then it is clear\n"
    "```\n"
)

PASSING_TEST = (
    "def test_qux_passes():\n"
    "    assert 1 + 1 == 2\n"
)


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    covers = {'AC-QUX-001': 'R-QUX-001', 'AC-QUX-002': 'R-QUX-002'}.get(criterion_id, 'R-QUX-001')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': covers,\n"
        "        'criterion_text': 'Given x When y Then z',\n"
        "        'requirement_text': 'R text',\n"
        "        'interface': '# Library\\n\\nNo callables.',\n"
        "        'glossary': 'Glossary.',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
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
        "owners: [team-qux]\n"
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
    write(comp / "interface" / "library.md", "# Library\n\nNo callables.\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — The qux module MUST import.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** — The qux spec MUST be clear.\n",
    )
    write(comp / "acceptance" / "AC-QUX-001.md", GEN_CRITERION)
    write(comp / "acceptance" / "AC-QUX-002.md", JUDGE_CRITERION)
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "A capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing.\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_author(log_path):
    def author(bundle):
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
                "content": PASSING_TEST,
            },
        }

    return author


def test_skipped_llm_judge_alone_does_not_fail(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, judge=None, test_author=make_author(log_path)
    )

    criteria = {c["id"]: c for c in field(report, "criteria")}
    assert set(criteria) == {"AC-QUX-001", "AC-QUX-002"}, json.dumps(
        list(criteria.values()), default=str
    )

    # Given: every generated-test criterion passes
    assert criteria["AC-QUX-001"]["kind"] == "generated-test"
    assert criteria["AC-QUX-001"]["result"] == "pass", criteria["AC-QUX-001"]
    # Given: the only llm-judge criterion is skipped
    assert criteria["AC-QUX-002"]["kind"] == "llm-judge"
    assert criteria["AC-QUX-002"]["result"] == "skipped", criteria["AC-QUX-002"]
    # Given: tests kill every mutant, no interface drift
    assert field(report, "mutation_score") == 1.0
    assert field(report, "interface_drift") is False
    assert list(field(report, "interface_drift_findings")) == []

    # Then: overall verdict is pass
    assert field(report, "overall") == "pass"