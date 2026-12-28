# hotdocs-criterion: sha256:c2592e85d6da27e5b9cbfa76fdb6f1664b13a10533231331f1ee6d828b8599ad
"""AC-VERIFY-005: a skipped llm-judge criterion alone never causes fail.

Given a component where every compiled and generated-test criterion passes,
its tests kill every mutant (mutation_score 1.0), interface_drift is false,
and the only llm-judge criterion is skipped, when verify runs, the overall
verdict is pass.
"""

import json
from pathlib import Path

import verifier_orchestrator


SLUG = "qux"
COMPONENT_ID = "comp-qux"
MODULE_NAME = "qux"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


GENERATED_CRITERION_TEXT = (
    "Given a qux module\n"
    "When its test runs\n"
    "Then the test passes"
)

JUDGE_CRITERION_TEXT = (
    "Given the qux interface\n"
    "When a reviewer reads it\n"
    "Then it is clear"
)


def acceptance_file(criterion_id, covers, kind, gherkin):
    return (
        "# " + criterion_id + "\n"
        "\n"
        "Covers: " + covers + "\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        + gherkin + "\n"
        "```\n"
    )


def requirement_file(req_id, text):
    return "# " + req_id + "\n\n**" + req_id + "** — " + text + "\n"


def assembler_source():
    covers = {"AC-QUX-001": "R-QUX-001", "AC-QUX-002": "R-QUX-002"}
    texts = {"AC-QUX-001": GENERATED_CRITERION_TEXT, "AC-QUX-002": JUDGE_CRITERION_TEXT}
    reqs = {
        "AC-QUX-001": "The qux module MUST load.",
        "AC-QUX-002": "The qux interface MUST be clear.",
    }
    return (
        "COVERS = " + repr(covers) + "\n"
        "TEXTS = " + repr(texts) + "\n"
        "REQS = " + repr(reqs) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': TEXTS.get(criterion_id, ''),\n"
        "        'requirement_text': REQS.get(criterion_id, ''),\n"
        "        'interface': " + repr("# Library\n\nThe qux module exposes nothing callable.") + ",\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return ProbeReport()\n"
    )


GENERATED_TEST_SOURCE = (
    "def test_qux_passes():\n"
    "    assert 1 + 1 == 2\n"
)


def build_fixture(repo_root, log_path):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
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
        "A fixture component for verification.\n",
    )
    write(comp / "constraints.md", "No constraints.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe qux module exposes nothing callable.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        requirement_file("R-QUX-001", "The qux module MUST load."),
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        requirement_file("R-QUX-002", "The qux interface MUST be clear."),
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        acceptance_file("AC-QUX-001", "R-QUX-001", "generated-test", GENERATED_CRITERION_TEXT),
    )
    write(
        comp / "acceptance" / "AC-QUX-002.md",
        acceptance_file("AC-QUX-002", "R-QUX-002", "llm-judge", JUDGE_CRITERION_TEXT),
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
        "# Qux capability\n"
        "\n"
        "A fixture capability realized by comp-qux.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Qux** — a fixture.\n")

    # Code under test: empty module, so no mutation site and no documented callable.
    write(repo_root / "gen" / SLUG / (MODULE_NAME + ".py"), "")

    # Stand-in dependencies.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source(log_path))


def test_skipped_llm_judge_alone_does_not_fail(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")
    build_fixture(repo_root, log_path)

    def test_author(bundle):
        with open(str(log_path), "a", encoding="utf-8") as fh:
            fh.write("test_author\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": GENERATED_TEST_SOURCE,
            },
        }

    report = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, judge=None, test_author=test_author
    )

    try:
        detail = json.dumps(report.to_dict(), indent=2, default=str)
    except Exception:  # pragma: no cover - diagnostics only
        detail = repr(report)

    criteria = {field(c, "id"): c for c in field(report, "criteria")}

    # Preconditions of the Given clause.
    assert "AC-QUX-001" in criteria, detail
    assert "AC-QUX-002" in criteria, detail
    assert field(criteria["AC-QUX-001"], "kind") == "generated-test", detail
    assert field(criteria["AC-QUX-001"], "result") == "pass", detail
    assert field(criteria["AC-QUX-002"], "kind") == "llm-judge", detail
    assert field(criteria["AC-QUX-002"], "result") == "skipped", detail
    for c in criteria.values():
        if field(c, "kind") in ("compiled", "generated-test"):
            assert field(c, "result") == "pass", detail
    assert field(report, "interface_drift") is False, detail
    assert field(report, "mutation_score") == 1.0, detail
    assert field(report, "mutation_killed") == field(report, "mutation_mutants"), detail
    assert field(report, "mutation_survivors") == [], detail

    # Then: the overall verdict is pass.
    assert field(report, "overall") == "pass", detail