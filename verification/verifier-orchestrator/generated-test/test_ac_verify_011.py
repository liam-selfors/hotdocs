# hotdocs-criterion: sha256:39770d4f40f1a792ac624346c6c6fafa43e49808cb3f2b0e7858ed21217f1c38
import json
import re
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FENCE = "`" * 3

CRITERIA = [
    ("AC-QUX-001", "R-QUX-001", "generated-test"),
    ("AC-QUX-002", "R-QUX-001", "generated-test"),
    ("AC-QUX-003", "R-QUX-002", "generated-test"),
    ("AC-QUX-004", "R-QUX-003", "llm-judge"),
]

GHERKIN_MARKER = "Given the qux widget is ready"
RATIONALE_MARKER = "qux-rationale-marker"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def acceptance_text(cid, covers, kind):
    return (
        "# " + cid + "\n"
        "\n"
        "Covers: " + covers + "\n"
        "Kind: " + kind + "\n"
        "\n"
        + FENCE + "gherkin\n"
        + GHERKIN_MARKER + " for " + cid + "\n"
        "When the qux check runs\n"
        "Then the qux check reports its outcome\n"
        + FENCE + "\n"
    )


def assembler_source():
    covers_map = {cid: covers for cid, covers, _ in CRITERIA}
    return (
        "COVERS = " + repr(covers_map) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': " + repr(GHERKIN_MARKER) + " + ' for ' + criterion_id,\n"
        "        'requirement_text': 'The qux thing MUST work.',\n"
        "        'interface': 'Qux interface.',\n"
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
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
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
    for rid in ("R-QUX-001", "R-QUX-002", "R-QUX-003"):
        write(
            comp / "requirements" / (rid + ".md"),
            "# " + rid + "\n\n**" + rid + "** — The qux thing MUST work.\n",
        )
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `qux` defines nothing callable.\n",
    )
    for cid, covers, kind in CRITERIA:
        write(comp / "acceptance" / (cid + ".md"), acceptance_text(cid, covers, kind))
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux works.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Qux** — a fixture.\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_test_author(log_path):
    passing = "def test_qux_ok():\n    assert 1 == 1\n"
    failing = (
        "def test_qux_bad():\n"
        "    expected = 5\n"
        "    actual = 3\n"
        "    assert actual == expected, " + repr(RATIONALE_MARKER) + "\n"
    )

    def test_author(bundle):
        cid = field(bundle, "criterion_id")
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(str(cid) + "\n")
        content = failing if cid == "AC-QUX-003" else passing
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_" + str(cid).lower().replace("-", "_") + ".py",
                "content": content,
            },
        }

    return test_author


def check_projection(rr):
    assert isinstance(rr, dict)
    assert rr == {"R-QUX-001": "pass", "R-QUX-002": "fail", "R-QUX-003": "fail"}
    for key, value in rr.items():
        assert isinstance(key, str) and re.fullmatch(r"R-[A-Z0-9]+-\d+", key)
        assert value in ("pass", "fail")
    dumped = json.dumps(rr)
    for forbidden in (
        "Given",
        "When",
        "Then",
        GHERKIN_MARKER,
        RATIONALE_MARKER,
        "rationale",
        "expected",
        "actual",
        "AC-QUX",
        "skipped",
    ):
        assert forbidden not in dumped


def test_requirement_results_projection(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, judge=None, test_author=make_test_author(log_path)
    )

    # Sanity: the criteria came out as the Given describes.
    results = {field(c, "id"): field(c, "result") for c in field(report, "criteria")}
    assert results.get("AC-QUX-001") == "pass"
    assert results.get("AC-QUX-002") == "pass"
    assert results.get("AC-QUX-003") == "fail"
    assert results.get("AC-QUX-004") == "skipped"

    check_projection(field(report, "requirement_results"))

    as_dict = report.to_dict()
    check_projection(as_dict["requirement_results"])
    # The JSON form serializes and round-trips the same projection.
    check_projection(json.loads(json.dumps(as_dict))["requirement_results"])