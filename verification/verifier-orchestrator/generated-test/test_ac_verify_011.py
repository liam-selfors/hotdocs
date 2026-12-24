# hotdocs-criterion: sha256:bfc4c64ff3864e888a7bedc92ef9494afc031ab672776635a1126292a873312d
import json
import re
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COVERS = {
    "AC-FOO-001": "R-FOO-001",
    "AC-FOO-002": "R-FOO-001",
    "AC-FOO-003": "R-FOO-002",
    "AC-FOO-004": "R-FOO-003",
}

KINDS = {
    "AC-FOO-001": "generated-test",
    "AC-FOO-002": "generated-test",
    "AC-FOO-003": "generated-test",
    "AC-FOO-004": "llm-judge",
}

REQ_TEXT = {
    "R-FOO-001": "**R-FOO-001** — The thing MUST hold together.",
    "R-FOO-002": "**R-FOO-002** — The other thing MUST hold together.",
    "R-FOO-003": "**R-FOO-003** — The prose MUST be clear.",
}

PASSING_TEST = "def test_holds():\n    assert 1 + 1 == 2\n"
FAILING_TEST = "def test_breaks():\n    assert 1 + 1 == 3\n"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def criterion_file(criterion_id):
    return (
        "# " + criterion_id + "\n"
        "\n"
        "Covers: " + COVERS[criterion_id] + "\n"
        "Kind: " + KINDS[criterion_id] + "\n"
        "\n"
        "```gherkin\n"
        "Given a widget unique to " + criterion_id + "\n"
        "When the widget is examined\n"
        "Then the widget behaves as expected for " + criterion_id + "\n"
        "```\n"
    )


def assembler_source():
    return (
        "COVERS = " + repr(COVERS) + "\n"
        "REQ_TEXT = " + repr(REQ_TEXT) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    covers = COVERS[criterion_id]\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': covers,\n"
        "        'criterion_text': 'Given a widget unique to ' + criterion_id"
        " + '\\nWhen the widget is examined\\nThen the widget behaves as expected for ' + criterion_id,\n"
        "        'requirement_text': REQ_TEXT[covers],\n"
        "        'interface': '# Library\\n\\nNo callables.',\n"
        "        'glossary': '# Glossary',\n"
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
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Widget** — a thing.\n")
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Users get foo.\n",
    )
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Does foo things.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", "# Library\n\nNo callables.\n")
    for rid, text in REQ_TEXT.items():
        write(comp / "requirements" / (rid + ".md"), "# " + rid + "\n\n" + text + "\n")
    for cid in COVERS:
        write(comp / "acceptance" / (cid + ".md"), criterion_file(cid))

    write(repo_root / "gen" / "foo" / "foo.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_test_author():
    def test_author(bundle):
        criterion_id = field(bundle, "criterion_id")
        content = FAILING_TEST if criterion_id == "AC-FOO-003" else PASSING_TEST
        return {
            "component_id": "comp-foo",
            "criterion_id": criterion_id,
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/foo/generated-test/test_"
                + criterion_id.lower().replace("-", "_")
                + ".py",
                "content": content,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author


def test_requirement_results_projection(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify(
        "comp-foo", repo_root, judge=None, test_author=make_test_author()
    )

    criteria = field(report, "criteria")
    by_id = {field(c, "id"): field(c, "result") for c in criteria}
    assert by_id.get("AC-FOO-001") == "pass"
    assert by_id.get("AC-FOO-002") == "pass"
    assert by_id.get("AC-FOO-003") == "fail"
    assert by_id.get("AC-FOO-004") == "skipped"

    expected = {"R-FOO-001": "pass", "R-FOO-002": "fail", "R-FOO-003": "fail"}

    results = field(report, "requirement_results")
    assert dict(results) == expected

    as_dict = report.to_dict()
    assert as_dict["requirement_results"] == expected

    for rr in (results, as_dict["requirement_results"]):
        for key, value in rr.items():
            assert isinstance(key, str)
            assert re.fullmatch(r"R-[A-Z0-9]+(-[A-Z0-9]+)*-\d+", key), key
            assert value in ("pass", "fail")
            assert not isinstance(value, (dict, list))

        dumped = json.dumps(rr)
        for forbidden in (
            "Given",
            "When",
            "Then",
            "widget",
            "gherkin",
            "rationale",
            "expected",
            "actual",
            "AC-FOO",
            "failure_detail",
        ):
            assert forbidden not in dumped, forbidden