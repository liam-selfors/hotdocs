# hotdocs-criterion: sha256:d5ac774feb5c4242b47dd4ecc1918aa9e39de9f9a1115801fd538de3da71868f
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GHERKIN_MARKER = "ZQXREQMAPMARKER"

CRITERIA = {
    "AC-FOO-001": ("R-FOO-001", "generated-test"),
    "AC-FOO-002": ("R-FOO-001", "generated-test"),
    "AC-FOO-003": ("R-FOO-002", "generated-test"),
    "AC-FOO-004": ("R-FOO-003", "llm-judge"),
}

TEST_SOURCES = {
    "AC-FOO-001": "def test_first_passes():\n    assert 1 + 1 == 2\n",
    "AC-FOO-002": "def test_second_passes():\n    assert 2 * 2 == 4\n",
    "AC-FOO-003": "def test_third_fails():\n    actual = 3\n    assert actual == 5\n",
}


def criterion_gherkin(criterion_id):
    return (
        "Given a widget named " + GHERKIN_MARKER + " for " + criterion_id + "\n"
        "When the widget is checked\n"
        "Then the widget reports ready\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component for requirement results.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "A fixture capability.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nbar(x)\n```\n",
    )
    for rid in ("R-FOO-001", "R-FOO-002", "R-FOO-003"):
        write(
            comp / "requirements" / (rid + ".md"),
            "# " + rid + "\n\n**" + rid + "** — The widget MUST be ready.\n",
        )
    for cid, (covers, kind) in CRITERIA.items():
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

    # The code under test: no mutation sites.
    write(repo_root / "gen" / "foo" / "foo.py", "")

    # spec-bundle-assembler stand-in.
    covers_map = {cid: covers for cid, (covers, _kind) in CRITERIA.items()}
    texts_map = {cid: criterion_gherkin(cid) for cid in CRITERIA}
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "COVERS = " + repr(covers_map) + "\n"
        "TEXTS = " + repr(texts_map) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': TEXTS.get(criterion_id, ''),\n"
        "        'requirement_text': " + repr("The widget MUST be ready.") + ",\n"
        "        'interface': " + repr("# Library\n\nbar(x)") + ",\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "    }\n",
    )

    # test-probe stand-in: every test is sound.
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
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n",
    )


def make_test_author(log_path):
    def test_author(bundle):
        criterion_id = field(bundle, "criterion_id")
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(str(criterion_id) + "\n")
        filename = "test_" + criterion_id.lower().replace("-", "_") + ".py"
        return {
            "component_id": "comp-foo",
            "criterion_id": criterion_id,
            "model": "stand-in-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/foo/generated-test/" + filename,
                "content": TEST_SOURCES[criterion_id],
            },
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author


def test_requirement_results_projection(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-foo", repo_root, judge=None, test_author=make_test_author(log_path)
    )

    # Sanity: the criteria came out as the Given describes.
    by_id = {field(c, "id"): field(c, "result") for c in field(report, "criteria")}
    assert by_id.get("AC-FOO-001") == "pass", by_id
    assert by_id.get("AC-FOO-002") == "pass", by_id
    assert by_id.get("AC-FOO-003") == "fail", by_id
    assert by_id.get("AC-FOO-004") == "skipped", by_id

    expected = {"R-FOO-001": "pass", "R-FOO-002": "fail", "R-FOO-003": "fail"}

    requirement_results = field(report, "requirement_results")
    assert isinstance(requirement_results, dict)
    assert requirement_results == expected

    for key, value in requirement_results.items():
        assert isinstance(key, str)
        assert isinstance(value, str)
        assert value in ("pass", "fail")

    dumped = json.dumps(requirement_results)
    for forbidden in (
        GHERKIN_MARKER,
        "Given",
        "When",
        "Then",
        "widget",
        "rationale",
        "expected",
        "actual",
        "failure_detail",
        "message",
    ):
        assert forbidden not in dumped, forbidden

    if hasattr(report, "to_dict"):
        as_dict = report.to_dict()
        assert as_dict["requirement_results"] == expected
        dumped_json = json.dumps(as_dict["requirement_results"])
        assert GHERKIN_MARKER not in dumped_json
        assert "rationale" not in dumped_json
        assert "expected" not in dumped_json
        assert "actual" not in dumped_json