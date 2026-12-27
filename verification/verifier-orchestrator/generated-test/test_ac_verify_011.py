# hotdocs-criterion: sha256:25de5e4124d5a88937b34d22f2bb7b27a0c9cd898ca0649a5394ec524bc4302c
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GHERKIN_MARKERS = [
    "ZEBRA_GIVEN_MARKER",
    "ZEBRA_WHEN_MARKER",
    "ZEBRA_THEN_MARKER",
]

CRITERIA = [
    ("AC-FOO-001", "R-FOO-001", "generated-test"),
    ("AC-FOO-002", "R-FOO-001", "generated-test"),
    ("AC-FOO-003", "R-FOO-002", "generated-test"),
    ("AC-FOO-004", "R-FOO-003", "llm-judge"),
]

PASSING_TEST = "def test_passes():\n    assert 1 == 1\n"
FAILING_TEST = "def test_fails():\n    assert 3 == 5\n"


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
        "owners: [team-a]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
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
        "owners: [team-a]\n"
        "---\n"
        "# Foo capability\n"
        "\n"
        "A fixture capability.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `foo` defines nothing callable.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    for rid in ("R-FOO-001", "R-FOO-002", "R-FOO-003"):
        write(
            comp / "requirements" / (rid + ".md"),
            "# " + rid + "\n\n**" + rid + "** — The thing MUST hold.\n",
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
            "Given a ZEBRA_GIVEN_MARKER setup for " + cid + "\n"
            "When the ZEBRA_WHEN_MARKER action happens\n"
            "Then the ZEBRA_THEN_MARKER outcome holds\n"
            "```\n",
        )
    write(repo_root / "gen" / "foo" / "foo.py", "")

    covers_map = {cid: covers for cid, covers, _ in CRITERIA}
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "COVERS = " + repr(covers_map) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': 'Given ZEBRA_GIVEN_MARKER When ZEBRA_WHEN_MARKER Then ZEBRA_THEN_MARKER',\n"
        "        'requirement_text': 'The thing MUST hold.',\n"
        "        'interface': '',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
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
        "    return _Report()\n",
    )


def make_test_author(log_path):
    def test_author(bundle):
        cid = bundle["criterion_id"] if isinstance(bundle, dict) or hasattr(bundle, "__getitem__") else bundle.criterion_id
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(str(cid) + "\n")
        content = FAILING_TEST if cid == "AC-FOO-003" else PASSING_TEST
        filename = "test_" + str(cid).lower().replace("-", "_") + ".py"
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/foo/generated-test/" + filename,
                "content": content,
            },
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

    # Sanity: the criteria ran as the Given describes.
    by_id = {field(c, "id"): c for c in field(report, "criteria")}
    assert field(by_id["AC-FOO-001"], "result") == "pass"
    assert field(by_id["AC-FOO-002"], "result") == "pass"
    assert field(by_id["AC-FOO-003"], "result") == "fail"
    assert field(by_id["AC-FOO-004"], "result") == "skipped"

    expected = {"R-FOO-001": "pass", "R-FOO-002": "fail", "R-FOO-003": "fail"}

    rr = field(report, "requirement_results")
    assert isinstance(rr, dict)
    assert rr == expected

    as_dict = report.to_dict()
    rr_json = field(as_dict, "requirement_results")
    assert rr_json == expected

    for results in (rr, rr_json):
        for key, value in results.items():
            assert isinstance(key, str) and key.startswith("R-FOO-")
            assert value in ("pass", "fail")
            assert not isinstance(value, (dict, list))
        serialized = json.dumps(results, sort_keys=True)
        for marker in GHERKIN_MARKERS:
            assert marker not in serialized
        for forbidden in ("Given", "When", "Then", "rationale", "expected", "actual",
                          "failure_detail", "message", "AC-FOO"):
            assert forbidden not in serialized