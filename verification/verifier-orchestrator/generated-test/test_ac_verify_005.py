# hotdocs-criterion: sha256:ce6eca0f2718d16c13619e3e76aeeee0c2027dbb2bfa2c797d4f92ccf9712416
"""AC-VERIFY-005: a skipped llm-judge criterion alone never causes fail.

Given a component whose only generated-test criterion passes, whose tests
kill every mutant (mutation_score 1.0), with no interface drift, and whose
only llm-judge criterion is skipped (no judge injected), verify's overall
verdict is pass.
"""

from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


COMPONENT_MD = (
    "---\n"
    "id: comp-qux\n"
    "title: Qux\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "realizes: [P-QUX]\n"
    "---\n"
    "\n"
    "# Qux\n"
    "\n"
    "## Purpose\n"
    "\n"
    "Adds one to a number.\n"
)

PRODUCT_MD = (
    "---\n"
    "id: P-QUX\n"
    "title: Qux capability\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "---\n"
    "\n"
    "# P-QUX\n"
    "\n"
    "Users can add one to a number.\n"
)

REQ_1 = (
    "# R-QUX-001\n"
    "\n"
    "**R-QUX-001** - `add_one(x)` MUST return `x + 1`.\n"
)

REQ_2 = (
    "# R-QUX-002\n"
    "\n"
    "**R-QUX-002** - The component's documentation MUST be clear.\n"
)

AC_1 = (
    "# AC-QUX-001\n"
    "\n"
    "Covers: R-QUX-001\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given the number 1\n"
    "When add_one is called with it\n"
    "Then the result is 2\n"
    "```\n"
)

AC_2 = (
    "# AC-QUX-002\n"
    "\n"
    "Covers: R-QUX-002\n"
    "Kind: llm-judge\n"
    "\n"
    "```gherkin\n"
    "Given the component's documentation\n"
    "When a reader reads it\n"
    "Then it is clear\n"
    "```\n"
)

INTERFACE_MD = (
    "# Library\n"
    "\n"
    "The module `qux` adds one to a number.\n"
)

QUX_PY = (
    "def add_one(x):\n"
    "    return x + 1\n"
)

ASSEMBLER_PY = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-' + criterion_id[3:],\n"
    "        'criterion_text': 'criterion text for ' + criterion_id,\n"
    "        'requirement_text': 'requirement text',\n"
    "        'interface': 'interface text',\n"
    "        'glossary': 'glossary text',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
)

PROBE_PY = (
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

AUTHORED_TEST = (
    "import qux\n"
    "\n"
    "\n"
    "def test_add_one():\n"
    "    assert qux.add_one(1) == 2\n"
    "    assert qux.add_one(-3) == -2\n"
    "    assert qux.add_one(10) == 11\n"
)


def build_fixture(repo_root):
    repo_root = Path(repo_root)
    comp = repo_root / "specs" / "components" / "qux"
    write(comp / "component.md", COMPONENT_MD)
    write(comp / "requirements" / "R-QUX-001.md", REQ_1)
    write(comp / "requirements" / "R-QUX-002.md", REQ_2)
    write(comp / "acceptance" / "AC-QUX-001.md", AC_1)
    write(comp / "acceptance" / "AC-QUX-002.md", AC_2)
    write(comp / "interface" / "library.md", INTERFACE_MD)
    write(repo_root / "specs" / "product" / "qux.md", PRODUCT_MD)
    write(repo_root / "gen" / "qux" / "qux.py", QUX_PY)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_PY,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_PY)


def make_test_author(log_path):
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
                "content": AUTHORED_TEST,
            },
        }

    return author


def test_skipped_llm_judge_alone_does_not_fail(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux",
        repo_root,
        judge=None,
        test_author=make_test_author(log_path),
    )

    criteria = field(report, "criteria")
    by_id = {field(c, "id"): c for c in criteria}

    # Preconditions of the Given clause.
    assert "AC-QUX-001" in by_id, criteria
    assert "AC-QUX-002" in by_id, criteria
    assert field(by_id["AC-QUX-001"], "kind") == "generated-test"
    assert field(by_id["AC-QUX-001"], "result") == "pass", by_id["AC-QUX-001"]
    assert field(by_id["AC-QUX-002"], "kind") == "llm-judge"
    assert field(by_id["AC-QUX-002"], "result") == "skipped", by_id["AC-QUX-002"]
    assert field(report, "interface_drift") is False, field(
        report, "interface_drift_findings"
    )
    assert field(report, "mutation_score") == 1.0, (
        field(report, "mutation_score"),
        field(report, "mutation_error"),
        field(report, "mutation_survivors"),
    )
    for c in criteria:
        if field(c, "kind") in ("compiled", "generated-test"):
            assert field(c, "result") == "pass", c

    # Then: the overall verdict is pass.
    assert field(report, "overall") == "pass", report.to_dict()
    assert report.to_dict()["overall"] == "pass"