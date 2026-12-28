# hotdocs-criterion: sha256:f4c388fa43a64c800ca040be257df0405a61c1f667e0c4825369e0a0cbf3226d
"""AC-VERIFY-005: a skipped llm-judge criterion alone never causes fail.

Given a component where every generated-test criterion passes, its tests
kill every mutant (mutation_score 1.0), interface_drift is false, and the
only llm-judge criterion is skipped, verify's overall verdict is pass.
"""

from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "```"

CRITERION_TEST_SOURCE = (
    "import qux\n"
    "\n"
    "\n"
    "def test_bar_returns_its_argument():\n"
    "    assert qux.bar(7) == 7\n"
    "    assert qux.bar('a') == 'a'\n"
    "    assert qux.bar(None) is None\n"
)

ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-' + criterion_id[3:],\n"
    "        'criterion_text': 'Given a value 7 When bar is called Then it returns 7',\n"
    "        'requirement_text': 'bar returns its argument unchanged.',\n"
    "        'interface': 'bar(x)',\n"
    "        'glossary': 'Glossary.',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
)

PROBE_SOURCE = (
    "class _ProbeReport:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _ProbeReport()\n"
)


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Qux** - the fixture component.\n",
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
        "# Qux capability\n"
        "\n"
        "Qux echoes values.\n",
    )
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
        "Echoes a value back.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n" + FENCE + "\nbar(x)\n" + FENCE + "\n\n`bar` returns `x` unchanged.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - `bar(x)` MUST return `x` unchanged.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - The interface text MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given a value 7\n"
        "When bar is called with it\n"
        "Then it returns 7\n"
        + FENCE + "\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-002.md",
        "# AC-QUX-002\n"
        "\n"
        "Covers: R-QUX-002\n"
        "Kind: llm-judge\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given the interface text of qux\n"
        "When a reader reads it\n"
        "Then it is clear\n"
        + FENCE + "\n",
    )

    # Code under test: no mutation site the tests could miss.
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def bar(x):\n    return x\n",
    )

    # Stand-in dependencies.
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
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": CRITERION_TEST_SOURCE,
            },
        }

    return test_author


def test_skipped_llm_judge_alone_does_not_fail_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "test_author.log"

    report = verifier_orchestrator.verify(
        "comp-qux",
        repo_root,
        judge=None,
        test_author=make_test_author(log_path),
    )

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    assert set(criteria) == {"AC-QUX-001", "AC-QUX-002"}, criteria

    # Given: the generated-test criterion passes.
    gen_test = criteria["AC-QUX-001"]
    assert field(gen_test, "kind") == "generated-test"
    assert field(gen_test, "result") == "pass", gen_test
    assert log_path.is_file() and log_path.read_text(encoding="utf-8").count("called") >= 1

    # Given: the only llm-judge criterion is skipped.
    judged = criteria["AC-QUX-002"]
    assert field(judged, "kind") == "llm-judge"
    assert field(judged, "result") == "skipped", judged

    # Given: tests kill every mutant, and no interface drift.
    assert field(report, "mutation_error") is None, field(report, "mutation_error")
    assert field(report, "mutation_score") == 1.0, field(report, "mutation_survivors")
    assert field(report, "interface_drift") is False, field(report, "interface_drift_findings")
    assert field(report, "interface_drift_findings") == []

    # Then: the overall verdict is pass.
    assert field(report, "overall") == "pass"

    as_dict = report.to_dict()
    assert as_dict["overall"] == "pass"