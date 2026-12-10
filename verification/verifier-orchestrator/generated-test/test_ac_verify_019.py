# hotdocs-criterion: sha256:36552bc4073fcd7f9de6c8c23a18a5a17b079c7796097b3bff0506f15bdc0635
import json
import shutil
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def requirement_text(rid):
    return (
        "# " + rid + "\n"
        "\n"
        "**" + rid + "** \u2014 `do_the_thing(x)` MUST return `x` unchanged.\n"
    )


def acceptance_text(aid, rid):
    return (
        "# " + aid + "\n"
        "\n"
        "Covers: " + rid + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a value is 1\n"
        "When do_the_thing is invoked with value\n"
        "Then result equals 1\n"
        "```\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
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
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "do_the_thing(x)\n"
        "```\n"
        "\n"
        "`do_the_thing` returns `x` unchanged.\n",
    )
    for n in ("001", "002"):
        rid = "R-FOO-" + n
        aid = "AC-FOO-" + n
        write(comp / "requirements" / (rid + ".md"), requirement_text(rid))
        write(comp / "acceptance" / (aid + ".md"), acceptance_text(aid, rid))
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** \u2014 a thing.\n")
    write(
        repo_root / "pipeline" / "foo" / "foo.py",
        "def do_the_thing(x):\n"
        "    return x\n",
    )


def characterization_source(second_passes, extra_0031=False):
    lines = [
        "def test_ac_foo_001_returns_value():",
        "    assert 1 + 1 == 2",
        "",
        "",
        "def test_ac_foo_001_other():",
        "    assert 'a' == 'a'",
        "",
        "",
        "def test_ac_foo_002_fails():",
        "    assert " + repr(1 if second_passes else 2) + " == 1",
        "",
    ]
    if extra_0031:
        lines += [
            "",
            "def test_ac_foo_0031_x():",
            "    assert True",
            "",
        ]
    return "\n".join(lines)


def by_id(report):
    return {c["id"]: c for c in field(report, "criteria")}


def run_verify(repo_root):
    return verifier_orchestrator.verify("comp-foo", repo_root)


def test_ac_verify_019_sealed_component_characterization(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    test_file = repo_root / "verification" / "foo" / "test_foo.py"
    write(test_file, characterization_source(second_passes=False))
    assert not (repo_root / "gen" / "foo").exists()

    # Scenario 1: one passing, one failing criterion
    report = run_verify(repo_root)
    crit = by_id(report)
    assert crit["AC-FOO-001"]["result"] == "pass"
    assert crit["AC-FOO-002"]["result"] == "fail"
    assert crit["AC-FOO-002"].get("failure_detail")
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"

    # Scenario 2: AC-FOO-002's test fixed
    write(test_file, characterization_source(second_passes=True))
    report = run_verify(repo_root)
    crit = by_id(report)
    assert crit["AC-FOO-001"]["result"] == "pass"
    assert crit["AC-FOO-002"]["result"] == "pass"
    assert field(report, "overall") == "pass"

    # Scenario 3: a third criterion with no matching test function
    comp = repo_root / "specs" / "components" / "foo"
    write(comp / "requirements" / "R-FOO-003.md", requirement_text("R-FOO-003"))
    write(comp / "acceptance" / "AC-FOO-003.md", acceptance_text("AC-FOO-003", "R-FOO-003"))
    write(test_file, characterization_source(second_passes=True, extra_0031=True))
    report = run_verify(repo_root)
    crit = by_id(report)
    assert crit["AC-FOO-001"]["result"] == "pass"
    assert crit["AC-FOO-002"]["result"] == "pass"
    assert crit["AC-FOO-003"]["result"] == "fail"
    detail = crit["AC-FOO-003"].get("failure_detail")
    assert detail is not None
    assert field(detail, "message") == "no characterization test"
    assert field(report, "overall") == "fail"
    before = report.to_dict()

    # Scenario 4: provenance manifest and __pycache__ are ignored
    write(
        repo_root / "pipeline" / "foo" / ".sealed-provenance.json",
        json.dumps({"owners": ["team-foo"], "source_sha256": "sha256:" + "0" * 64}),
    )
    pycache = repo_root / "pipeline" / "foo" / "__pycache__"
    pycache.mkdir(parents=True, exist_ok=True)
    (pycache / "junk.cpython-312.pyc").write_bytes(b"\x00\x01not really bytecode")
    report = run_verify(repo_root)
    assert report.to_dict() == before
    crit = by_id(report)
    assert crit["AC-FOO-003"]["result"] == "fail"
    assert field(crit["AC-FOO-003"]["failure_detail"], "message") == "no characterization test"
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"

    # Scenario 5: source directory removed -> overall fail, no exception
    shutil.rmtree(repo_root / "pipeline" / "foo")
    report = run_verify(repo_root)
    assert field(report, "overall") == "fail"