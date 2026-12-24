# hotdocs-criterion: sha256:e8f7e2d381b73c2582a6374f6d6ca536c304b0b72f3b18d16b499688b0004faf
"""AC-VERIFY-005: a skipped llm-judge criterion alone never causes fail.

Given a component where every compiled and generated-test criterion passes,
its tests kill every mutant (mutation_score 1.0), interface_drift is false,
and the only llm-judge criterion is skipped, when verify runs, the overall
verdict is pass.
"""

import shutil
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    covers = {'AC-QUX-001': 'R-QUX-001', 'AC-QUX-002': 'R-QUX-002'}.get(criterion_id, 'R-QUX-001')\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': covers,\n"
    "        'criterion_text': 'Given the qux module When its tests run Then they pass',\n"
    "        'requirement_text': 'Qux MUST be importable.',\n"
    "        'interface': 'The module qux defines no callables.',\n"
    "        'glossary': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
)

PROBE_SOURCE = (
    "class _Report:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)

AUTHORED_TEST = (
    "import qux\n"
    "\n"
    "\n"
    "def test_qux_is_importable():\n"
    "    assert qux is not None\n"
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
        "Qux is a fixture component with no callables.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `qux` defines no callables.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — The module `qux` MUST be importable.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** — The qux spec MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the qux module\n"
        "When its tests import it\n"
        "Then the import succeeds\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-002.md",
        "# AC-QUX-002\n"
        "\n"
        "Covers: R-QUX-002\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the qux spec\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux exists.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNone.\n")

    # The code under test: an empty module, so there is no mutation site
    # (mutation_score 1.0) and no documented callable can drift.
    write(repo_root / "gen" / "qux" / "qux.py", "")

    # Stand-ins for dependencies.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)

    # Supply the real criterion compiler in repo_root rather than relying on
    # verify's fallback to the tool root.
    live = (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]
    live_compiler = live / "pipeline" / "criterion-compiler"
    if live_compiler.is_dir():
        shutil.copytree(
            live_compiler,
            repo_root / "pipeline" / "criterion-compiler",
            ignore=shutil.ignore_patterns("__pycache__"),
        )


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "component_id": "comp-qux",
            "criterion_id": "AC-QUX-001",
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": AUTHORED_TEST,
            },
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author


def test_skipped_llm_judge_alone_does_not_fail_verdict(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "test_author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, judge=None, test_author=make_test_author(log_path)
    )

    # The test_author stand-in actually ran for the generated-test criterion.
    assert log_path.is_file()
    assert log_path.read_text(encoding="utf-8").count("called") >= 1

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    assert set(criteria) == {"AC-QUX-001", "AC-QUX-002"}

    gen_test = criteria["AC-QUX-001"]
    assert field(gen_test, "kind") == "generated-test"
    assert field(gen_test, "result") == "pass"

    judged = criteria["AC-QUX-002"]
    assert field(judged, "kind") == "llm-judge"
    assert field(judged, "result") == "skipped"

    # The Given's other conditions hold.
    assert field(report, "mutation_score") == 1.0
    assert field(report, "interface_drift") is False
    assert field(report, "interface_drift_findings") == []

    # Then: the skipped finding alone never causes fail.
    assert field(report, "overall") == "pass"
    assert report.to_dict()["overall"] == "pass"