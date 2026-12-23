# hotdocs-criterion: sha256:a8bab34c06590eb0f6e032596b9d1863857c707afc871b12e291b1116607cf48
"""AC-VERIFY-011: requirement_results is the per-R-id pass/fail projection.

Two criteria cover R-QUX-001 (both pass), one covers R-QUX-002 (fails), and an
llm-judge criterion covers R-QUX-003 and is skipped (no judge configured).
requirement_results must be exactly
{"R-QUX-001": "pass", "R-QUX-002": "fail", "R-QUX-003": "fail"} and hold
nothing but R-id keys and pass/fail values.
"""

import json
from pathlib import Path

import verifier_orchestrator


SLUG = "qux"
COMPONENT_ID = "comp-qux"

CRITERIA = [
    ("AC-QUX-001", "R-QUX-001", "generated-test"),
    ("AC-QUX-002", "R-QUX-001", "generated-test"),
    ("AC-QUX-003", "R-QUX-002", "generated-test"),
    ("AC-QUX-004", "R-QUX-003", "llm-judge"),
]

GIVEN_MARK = "Given a qux widget marker"
WHEN_MARK = "When the qux widget is poked marker"
THEN_MARK = "Then the qux widget answers marker"

PASSING_TEST = "def test_passes():\n    assert 1 + 1 == 2\n"
FAILING_TEST = "def test_fails():\n    assert 1 + 1 == 3\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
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
        "A fixture component for verification.\n",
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
        "The qux capability.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `qux` exposes nothing callable yet.\n",
    )
    for rid in ("R-QUX-001", "R-QUX-002", "R-QUX-003"):
        write(
            comp / "requirements" / (rid + ".md"),
            "# " + rid + "\n\n**" + rid + "** - The qux widget MUST behave.\n",
        )
    for cid, covers, kind in CRITERIA:
        write(
            comp / "acceptance" / (cid + ".md"),
            "# " + cid + "\n"
            "\n"
            "Covers: " + covers + "\n"
            "Kind: " + kind + "\n"
            "\n"
            "```gherkin\n"
            + GIVEN_MARK + " " + cid + "\n"
            + WHEN_MARK + " " + cid + "\n"
            + THEN_MARK + " " + cid + "\n"
            "```\n",
        )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Qux** - a widget.\n")

    # Code under test: empty module (tests import nothing from it).
    write(repo_root / "gen" / SLUG / "qux.py", "")

    # spec-bundle-assembler stand-in.
    covers_map = {cid: covers for cid, covers, _ in CRITERIA}
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "COVERS = " + repr(covers_map) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': " + repr(GIVEN_MARK) + " + ' ' + criterion_id,\n"
        "        'requirement_text': 'The qux widget MUST behave.',\n"
        "        'interface': '# Library',\n"
        "        'glossary': '# Glossary',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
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


def make_test_author(log_path):
    def bundle_value(bundle, name):
        try:
            return bundle[name]
        except (TypeError, KeyError):
            return getattr(bundle, name)

    def test_author_stand_in(bundle):
        cid = bundle_value(bundle, "criterion_id")
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(str(cid) + "\n")
        content = FAILING_TEST if cid == "AC-QUX-003" else PASSING_TEST
        filename = "test_" + str(cid).lower().replace("-", "_") + ".py"
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/" + filename,
                "content": content,
            },
        }

    return test_author_stand_in


def contains_forbidden_text(value):
    """True if any string anywhere in value carries Gherkin/rationale text."""
    if isinstance(value, dict):
        return any(contains_forbidden_text(k) or contains_forbidden_text(v) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return any(contains_forbidden_text(v) for v in value)
    if isinstance(value, str):
        lowered = value.lower()
        for bad in ("given", "when ", "then", "marker", "rationale", "expected", "actual", "qux widget"):
            if bad in lowered:
                return True
    return False


def test_requirement_results_projection(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "author_calls.log"

    report = verifier_orchestrator.verify(
        COMPONENT_ID,
        repo_root,
        judge=None,
        test_author=make_test_author(log_path),
    )

    # Sanity: the criteria came out as the Given clause describes.
    criteria = field(report, "criteria")
    by_id = {field(c, "id"): field(c, "result") for c in criteria}
    assert by_id.get("AC-QUX-001") == "pass", by_id
    assert by_id.get("AC-QUX-002") == "pass", by_id
    assert by_id.get("AC-QUX-003") == "fail", by_id
    assert by_id.get("AC-QUX-004") == "skipped", by_id

    expected = {"R-QUX-001": "pass", "R-QUX-002": "fail", "R-QUX-003": "fail"}

    rr = field(report, "requirement_results")
    assert isinstance(rr, dict)
    assert rr == expected
    assert set(rr.keys()) == {"R-QUX-001", "R-QUX-002", "R-QUX-003"}
    for key, value in rr.items():
        assert isinstance(key, str) and key.startswith("R-")
        assert value in ("pass", "fail")
        assert not isinstance(value, (dict, list))
    assert not contains_forbidden_text(rr)

    # The JSON form carries the same projection, and nothing more.
    as_dict = report.to_dict()
    json_rr = as_dict["requirement_results"]
    assert json_rr == expected
    assert json.loads(json.dumps(json_rr)) == expected
    assert not contains_forbidden_text(json_rr)