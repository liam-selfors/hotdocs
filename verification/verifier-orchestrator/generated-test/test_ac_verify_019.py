# hotdocs-criterion: sha256:45440eb4a16eaa1bc22b1a77a4b81eae65417af715dc0a5e9c57cc132d3a79c6
import shutil
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(repo_root, rel, text):
    path = Path(repo_root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def requirement_source(n):
    rid = "R-FOO-00" + str(n)
    return (
        "# " + rid + "\n"
        "\n"
        "**" + rid + "** — `do_the_thing(x)` MUST return `x` unchanged.\n"
    )


def acceptance_source(n):
    aid = "AC-FOO-00" + str(n)
    rid = "R-FOO-00" + str(n)
    return (
        "# " + aid + "\n"
        "\n"
        "Covers: " + rid + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a value 1\n"
        "When do_the_thing is called with it\n"
        "Then it returns 1\n"
        "```\n"
    )


def characterization_source(second_passes, extra=""):
    text = (
        "def test_ac_foo_001_returns_value():\n"
        "    assert 1 == 1\n"
        "\n"
        "\n"
        "def test_ac_foo_001_other():\n"
        "    assert 2 == 2\n"
        "\n"
        "\n"
    )
    if second_passes:
        text += (
            "def test_ac_foo_002_fails():\n"
            "    assert True\n"
        )
    else:
        text += (
            "def test_ac_foo_002_fails():\n"
            "    assert False, 'deliberately failing'\n"
        )
    return text + extra


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-' + criterion_id[3:],\n"
        "        'criterion_text': 'Given a value When called Then returned',\n"
        "        'requirement_text': 'do_the_thing returns x',\n"
        "        'interface': 'do_the_thing(x)',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def build_fixture(repo_root, second_passes=False, criteria=(1, 2)):
    repo_root = Path(repo_root)
    write(
        repo_root,
        "specs/components/foo/component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: pipeline/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Does the thing.\n",
    )
    write(
        repo_root,
        "specs/components/foo/interface/library.md",
        "# Library\n"
        "\n"
        "```\n"
        "do_the_thing(x)\n"
        "```\n"
        "\n"
        "`do_the_thing` returns `x` unchanged.\n",
    )
    write(repo_root, "specs/components/foo/constraints.md", "# Constraints\n\nNone.\n")
    write(repo_root, "specs/glossary.md", "# Glossary\n\n- **Thing** — a thing.\n")
    for n in criteria:
        add_criterion(repo_root, n)
    write(
        repo_root,
        "pipeline/foo/foo.py",
        "def do_the_thing(x):\n"
        "    return x\n",
    )
    write(repo_root, "verification/foo/test_foo.py", characterization_source(second_passes))
    write(repo_root, "gen/spec-bundle-assembler/spec_bundle_assembler.py", assembler_source())
    assert not (repo_root / "gen" / "foo").exists()
    return repo_root


def add_criterion(repo_root, n):
    write(repo_root, "specs/components/foo/requirements/R-FOO-00" + str(n) + ".md", requirement_source(n))
    write(repo_root, "specs/components/foo/acceptance/AC-FOO-00" + str(n) + ".md", acceptance_source(n))


def criterion(report, cid):
    matches = [c for c in field(report, "criteria") if field(c, "id") == cid]
    assert len(matches) == 1, "expected exactly one entry for " + cid
    return matches[0]


def has_key(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def snapshot(report):
    return {
        "criteria": sorted(
            (field(c, "id"), field(c, "kind"), field(c, "result"))
            for c in field(report, "criteria")
        ),
        "interface_drift": field(report, "interface_drift"),
        "interface_drift_findings": list(field(report, "interface_drift_findings")),
        "mutation_score": field(report, "mutation_score"),
        "overall": field(report, "overall"),
    }


def test_sealed_failing_characterization_test_fails_criterion_and_overall(tmp_path):
    repo_root = build_fixture(tmp_path / "repo")
    report = verifier_orchestrator.verify("comp-foo", repo_root)

    c1 = criterion(report, "AC-FOO-001")
    assert field(c1, "result") == "pass"

    c2 = criterion(report, "AC-FOO-002")
    assert field(c2, "result") == "fail"
    assert has_key(c2, "failure_detail")
    assert field(c2, "failure_detail")

    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"


def test_sealed_fixed_characterization_test_makes_overall_pass(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", second_passes=False)
    first = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(first, "overall") == "fail"

    write(repo_root, "verification/foo/test_foo.py", characterization_source(True))
    report = verifier_orchestrator.verify("comp-foo", repo_root)

    assert field(criterion(report, "AC-FOO-001"), "result") == "pass"
    assert field(criterion(report, "AC-FOO-002"), "result") == "pass"
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "pass"


def test_sealed_criterion_without_matching_test_fails(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", second_passes=True, criteria=(1, 2, 3))

    report = verifier_orchestrator.verify("comp-foo", repo_root)
    c3 = criterion(report, "AC-FOO-003")
    assert field(c3, "result") == "fail"
    assert field(field(c3, "failure_detail"), "message") == "no characterization test"
    assert field(criterion(report, "AC-FOO-001"), "result") == "pass"
    assert field(criterion(report, "AC-FOO-002"), "result") == "pass"
    assert field(report, "overall") == "fail"

    extra = (
        "\n"
        "\n"
        "def test_ac_foo_0031_x():\n"
        "    assert True\n"
    )
    write(repo_root, "verification/foo/test_foo.py", characterization_source(True, extra))

    report = verifier_orchestrator.verify("comp-foo", repo_root)
    c3 = criterion(report, "AC-FOO-003")
    assert field(c3, "result") == "fail"
    assert field(field(c3, "failure_detail"), "message") == "no characterization test"
    assert field(report, "overall") == "fail"


def test_sealed_provenance_and_pycache_are_ignored(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", second_passes=True)
    before = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(before, "overall") == "pass"

    write(
        repo_root,
        "pipeline/foo/.sealed-provenance.json",
        '{"owners": ["team-foo"], "source_sha256": "sha256:' + "0" * 64 + '", "verdict": "pass"}\n',
    )
    pycache = repo_root / "pipeline" / "foo" / "__pycache__"
    pycache.mkdir(parents=True, exist_ok=True)
    (pycache / "foo.cpython-312.pyc").write_bytes(b"\x00\x01not really bytecode\xff")

    after = verifier_orchestrator.verify("comp-foo", repo_root)
    assert snapshot(after) == snapshot(before)
    assert field(after, "overall") == "pass"


def test_sealed_missing_source_directory_fails_overall(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", second_passes=True)
    before = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(before, "overall") == "pass"

    shutil.rmtree(repo_root / "pipeline" / "foo")
    assert not (repo_root / "pipeline" / "foo").exists()

    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "overall") == "fail"