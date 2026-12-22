# hotdocs-criterion: sha256:d13b2b9ac205c23fc72ee64f5b12082be0379f293670f6071e14b26a025f4c2b
"""AC-VERIFY-011: requirement_results is a pure R-id -> pass/fail projection.

Given a component with two criteria covering R-FOO-001 (both pass) and one
criterion covering R-FOO-002 (fails), plus an llm-judge criterion covering
R-FOO-003 that is skipped (no model configured), when verify runs,
requirement_results is {"R-FOO-001": "pass", "R-FOO-002": "fail",
"R-FOO-003": "fail"} and contains no Gherkin text, rationale, or
expected/actual values anywhere in it.
"""

import json
import re
from pathlib import Path

import verifier_orchestrator


MARKER = "zebracornquux"

CRITERIA = [
    ("AC-FOO-001", "R-FOO-001", "generated-test"),
    ("AC-FOO-002", "R-FOO-001", "generated-test"),
    ("AC-FOO-003", "R-FOO-002", "generated-test"),
    ("AC-FOO-004", "R-FOO-003", "llm-judge"),
]

PASSING_TEST = "def test_passes():\n    assert 1 == 1\n"
FAILING_TEST = "def test_fails():\n    assert 1 == 2, 'expected 1 actual 2'\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def criterion_gherkin(criterion_id):
    return (
        "Given a " + MARKER + " widget for " + criterion_id + "\n"
        "When the " + MARKER + " widget is examined\n"
        "Then the " + MARKER + " widget is expected to behave\n"
    )


def assembler_source(log_path):
    mapping = {cid: covers for cid, covers, _kind in CRITERIA}
    texts = {cid: criterion_gherkin(cid) for cid, _covers, _kind in CRITERIA}
    return (
        "import json\n"
        "\n"
        "COVERS = " + repr(mapping) + "\n"
        "TEXTS = " + repr(texts) + "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(criterion_id + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': TEXTS.get(criterion_id, ''),\n"
        "        'requirement_text': 'Requirement text for ' + COVERS.get(criterion_id, ''),\n"
        "        'interface': '# Library\\n\\nNo callables.\\n',\n"
        "        'glossary': '# Glossary\\n',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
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


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", "# Library\n\nNo callables.\n")
    for rid in ("R-FOO-001", "R-FOO-002", "R-FOO-003"):
        write(
            comp / "requirements" / (rid + ".md"),
            "# " + rid + "\n\n**" + rid + "** — The widget MUST behave.\n",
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
            + criterion_gherkin(cid)
            + "```\n",
        )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "foo" / "foo.py", "")


def test_requirement_results_projection(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    assembler_log = tmp_path / "assembler.log"
    probe_log = tmp_path / "probe.log"
    author_log = tmp_path / "author.log"

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(assembler_log),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source(probe_log))

    def test_author(bundle):
        criterion_id = bundle["criterion_id"] if isinstance(bundle, dict) else getattr(bundle, "criterion_id")
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write(criterion_id + "\n")
        content = FAILING_TEST if criterion_id == "AC-FOO-003" else PASSING_TEST
        filename = "test_" + criterion_id.lower().replace("-", "_") + ".py"
        return {
            "component_id": "comp-foo",
            "criterion_id": criterion_id,
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/foo/generated-test/" + filename,
                "content": content,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    report = verifier_orchestrator.verify(
        "comp-foo", repo_root, judge=None, test_author=test_author
    )

    # Sanity: the per-criterion results are what the Given describes.
    results = {}
    for c in field(report, "criteria"):
        results[field(c, "id")] = field(c, "result")
    assert results.get("AC-FOO-001") == "pass", results
    assert results.get("AC-FOO-002") == "pass", results
    assert results.get("AC-FOO-003") == "fail", results
    assert results.get("AC-FOO-004") == "skipped", results

    expected = {"R-FOO-001": "pass", "R-FOO-002": "fail", "R-FOO-003": "fail"}

    rr = field(report, "requirement_results")
    assert isinstance(rr, dict)
    assert rr == expected

    as_dict = report.to_dict()
    rr_json = as_dict["requirement_results"]
    assert rr_json == expected

    for mapping in (rr, rr_json):
        for key, value in mapping.items():
            assert isinstance(key, str)
            assert re.fullmatch(r"R-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d+", key), key
            assert value in ("pass", "fail"), value
            assert isinstance(value, str)

    dumped = json.dumps(rr_json)
    for forbidden in (MARKER, "Given", "When", "Then", "rationale", "expected", "actual",
                      "failure_detail", "message", "assert"):
        assert forbidden not in dumped, forbidden