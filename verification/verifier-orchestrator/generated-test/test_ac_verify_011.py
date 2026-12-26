# hotdocs-criterion: sha256:ec6c9c0988c1792dc9cab6fd5a8e238db3c1f050e9ab665dee4d6f350cf9c3e5
import json
import re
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


def build_fixture(repo_root):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** - a thing.\n")
    write(
        repo_root / "specs" / "product" / "foo-capability.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n\n"
        "# Foo capability\n\n"
        "A capability the foo component realizes.\n",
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
        "---\n\n"
        "# Foo\n\n"
        "## Purpose\n\n"
        "A fixture component.\n",
    )
    write(comp / "constraints.md", "No constraints.\n")
    write(comp / "interface" / "library.md", "# Library\n\nThe module `foo` defines nothing public.\n")
    for rid in ("R-FOO-001", "R-FOO-002", "R-FOO-003"):
        write(
            comp / "requirements" / (rid + ".md"),
            "# " + rid + "\n\n**" + rid + "** - The component MUST behave.\n",
        )
    for cid in sorted(COVERS):
        write(
            comp / "acceptance" / (cid + ".md"),
            "# " + cid + "\n\n"
            "Covers: " + COVERS[cid] + "\n"
            "Kind: " + KINDS[cid] + "\n\n"
            "```gherkin\n"
            "Given a sample setup\n"
            "When the sample runs\n"
            "Then the sample behaves\n"
            "```\n",
        )
    write(repo_root / "gen" / "foo" / "foo.py", "")

    assembler_src = (
        "COVERS = " + repr(COVERS) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': " + repr("Given a sample setup\nWhen the sample runs\nThen the sample behaves") + ",\n"
        "        'requirement_text': " + repr("The component MUST behave.") + ",\n"
        "        'interface': " + repr("# Library\n\nThe module foo defines nothing public.") + ",\n"
        "        'glossary': " + repr("# Glossary") + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_src)

    probe_src = (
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
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_src)


def make_test_author(log_path):
    def test_author(bundle):
        cid = bundle["criterion_id"] if isinstance(bundle, dict) else getattr(bundle, "criterion_id")
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(str(cid) + "\n")
        content = FAILING_TEST if cid == "AC-FOO-003" else PASSING_TEST
        name = "test_" + str(cid).lower().replace("-", "_") + ".py"
        return {
            "component_id": "comp-foo",
            "criterion_id": cid,
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {"path": "verification/foo/generated-test/" + name, "content": content},
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author


def check_projection(rr):
    assert isinstance(rr, dict)
    assert rr == {"R-FOO-001": "pass", "R-FOO-002": "fail", "R-FOO-003": "fail"}
    for key, value in rr.items():
        assert isinstance(key, str)
        assert re.fullmatch(r"R-[A-Z0-9]+-[0-9]+", key)
        assert isinstance(value, str)
        assert value in ("pass", "fail")
    dumped = json.dumps(rr)
    for forbidden in (
        "Given",
        "When",
        "Then",
        "gherkin",
        "rationale",
        "expected",
        "actual",
        "failure_detail",
        "message",
        "AC-FOO",
    ):
        assert forbidden not in dumped


def test_requirement_results_projection(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-foo", repo_root, judge=None, test_author=make_test_author(log_path)
    )

    criteria = field(report, "criteria")
    results = {field(c, "id"): field(c, "result") for c in criteria}
    assert results.get("AC-FOO-001") == "pass"
    assert results.get("AC-FOO-002") == "pass"
    assert results.get("AC-FOO-003") == "fail"
    assert results.get("AC-FOO-004") == "skipped"

    check_projection(field(report, "requirement_results"))

    as_dict = report.to_dict()
    check_projection(as_dict["requirement_results"])
    json.dumps(as_dict["requirement_results"])