# hotdocs-criterion: sha256:a08c30708206ba1ec28b609ef546105769d5cf5122d13ea83c0a60aca4e084e6
"""AC-VERIFY-011: requirement_results is the per-R-id pass/fail projection.

Two criteria cover R-FOO-001 (both pass), one covers R-FOO-002 (fails),
and an llm-judge criterion covers R-FOO-003 and is skipped because no
judge is configured. requirement_results must be exactly
{"R-FOO-001": "pass", "R-FOO-002": "fail", "R-FOO-003": "fail"} and hold
no Gherkin text, rationale or expected/actual values.
"""

import json
from pathlib import Path

import verifier_orchestrator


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

PASSING_TEST = "def test_passes():\n    assert 1 == 1\n"
FAILING_TEST = "def test_fails():\n    assert 1 == 2\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "COVERS = " + repr(COVERS) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS[criterion_id],\n"
        "        'criterion_text': " + repr("Given a zebra marker\nWhen a yak marker\nThen a walrus marker") + ",\n"
        "        'requirement_text': " + repr("requirement text") + ",\n"
        "        'interface': " + repr("interface text") + ",\n"
        "        'glossary': '',\n"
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
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "P-FOO.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# Foo capability\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `foo` exposes nothing callable.\n",
    )
    for rid in ("R-FOO-001", "R-FOO-002", "R-FOO-003"):
        write(
            comp / "requirements" / (rid + ".md"),
            "# " + rid + "\n\n**" + rid + "** — The component MUST behave.\n",
        )
    for cid, rid in COVERS.items():
        write(
            comp / "acceptance" / (cid + ".md"),
            "# " + cid + "\n"
            "\n"
            "Covers: " + rid + "\n"
            "Kind: " + KINDS[cid] + "\n"
            "\n"
            "```gherkin\n"
            "Given a zebra marker\n"
            "When a yak marker\n"
            "Then a walrus marker\n"
            "```\n",
        )
    write(repo_root / "gen" / "foo" / "foo.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_test_author(log_path):
    def author(bundle):
        cid = bundle["criterion_id"] if isinstance(bundle, dict) else getattr(bundle, "criterion_id")
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write(cid + "\n")
        content = FAILING_TEST if cid == "AC-FOO-003" else PASSING_TEST
        return {
            "model": "stub-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/foo/generated-test/test_" + cid.lower().replace("-", "_") + ".py",
                "content": content,
            },
        }

    return author


def test_requirement_results_projection(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-foo",
        repo_root,
        judge=None,
        test_author=make_test_author(log_path),
        mutate=False,
    )

    criteria = {field(c, "id"): field(c, "result") for c in field(report, "criteria")}
    assert criteria.get("AC-FOO-001") == "pass", criteria
    assert criteria.get("AC-FOO-002") == "pass", criteria
    assert criteria.get("AC-FOO-003") == "fail", criteria
    assert criteria.get("AC-FOO-004") == "skipped", criteria

    expected = {"R-FOO-001": "pass", "R-FOO-002": "fail", "R-FOO-003": "fail"}

    results = field(report, "requirement_results")
    assert isinstance(results, dict)
    assert results == expected

    as_dict = report.to_dict()
    dict_results = field(as_dict, "requirement_results")
    assert dict_results == expected

    for source in (results, dict_results):
        for key, value in source.items():
            assert isinstance(key, str) and key.startswith("R-FOO-"), key
            assert value in ("pass", "fail"), value
        text = json.dumps(source)
        for forbidden in (
            "Given", "When", "Then", "zebra", "yak", "walrus",
            "rationale", "expected", "actual", "failure_detail", "message",
        ):
            assert forbidden not in text, (forbidden, text)