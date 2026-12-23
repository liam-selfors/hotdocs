# hotdocs-criterion: sha256:98d947905a805df4c5e0bb0ee8f69d58d7a8c5fb2a3b6be8a5f579581422bc36
import shutil
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def requirement_text(rid):
    return "# " + rid + "\n\n**" + rid + "** — foo MUST do the thing.\n"


def acceptance_text(aid, rid):
    return (
        "# " + aid + "\n\n"
        "Covers: " + rid + "\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given a value x\n"
        "When do_the_thing is called with x\n"
        "Then it returns a value\n"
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
        "owners: [team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: pipeline/foo/\n"
        "---\n\n"
        "# Foo\n\n"
        "## Purpose\n\n"
        "Does the thing.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n"
        "```\n"
        "do_the_thing(x)\n"
        "```\n\n"
        "`do_the_thing` returns its argument.\n",
    )
    for n in ("001", "002"):
        write(comp / "requirements" / ("R-FOO-" + n + ".md"), requirement_text("R-FOO-" + n))
        write(
            comp / "acceptance" / ("AC-FOO-" + n + ".md"),
            acceptance_text("AC-FOO-" + n, "R-FOO-" + n),
        )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** — a thing.\n")
    write(
        repo_root / "pipeline" / "foo" / "foo.py",
        "def do_the_thing(x):\n    return x\n",
    )


def characterization_source(second_passes, with_0031):
    src = (
        "def test_ac_foo_001_returns_value():\n"
        "    assert 1 + 1 == 2\n\n\n"
        "def test_ac_foo_001_other():\n"
        "    assert True\n\n\n"
        "def test_ac_foo_002_fails():\n"
    )
    if second_passes:
        src += "    assert 2 == 2\n"
    else:
        src += "    assert 1 == 2, 'deliberate failure'\n"
    if with_0031:
        src += "\n\ndef test_ac_foo_0031_x():\n    assert True\n"
    return src


def write_tests(repo_root, second_passes, with_0031=False):
    vdir = repo_root / "verification" / "foo"
    cache = vdir / "__pycache__"
    if cache.exists():
        shutil.rmtree(cache)
    write(vdir / "test_foo.py", characterization_source(second_passes, with_0031))


def by_id(report):
    return {c["id"]: c for c in field(report, "criteria")}


def summary(report):
    return (
        sorted((c["id"], c["result"]) for c in field(report, "criteria")),
        field(report, "overall"),
        field(report, "interface_drift"),
        list(field(report, "interface_drift_findings")),
        field(report, "mutation_score"),
    )


def test_sealed_component_verified_by_characterization_tests(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    write_tests(repo_root, second_passes=False)
    assert not (repo_root / "gen" / "foo").exists()

    # Scenario 1
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crit = by_id(report)
    assert crit["AC-FOO-001"]["result"] == "pass"
    assert crit["AC-FOO-002"]["result"] == "fail"
    assert crit["AC-FOO-002"].get("failure_detail")
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"

    # Scenario 2: fix AC-FOO-002's test
    write_tests(repo_root, second_passes=True)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crit = by_id(report)
    assert crit["AC-FOO-001"]["result"] == "pass"
    assert crit["AC-FOO-002"]["result"] == "pass"
    assert field(report, "overall") == "pass"

    # Scenario 3: third criterion with no matching test
    comp = repo_root / "specs" / "components" / "foo"
    write(comp / "requirements" / "R-FOO-003.md", requirement_text("R-FOO-003"))
    write(comp / "acceptance" / "AC-FOO-003.md", acceptance_text("AC-FOO-003", "R-FOO-003"))
    write_tests(repo_root, second_passes=True, with_0031=True)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crit = by_id(report)
    assert crit["AC-FOO-001"]["result"] == "pass"
    assert crit["AC-FOO-002"]["result"] == "pass"
    assert crit["AC-FOO-003"]["result"] == "fail"
    assert crit["AC-FOO-003"]["failure_detail"]["message"] == "no characterization test"
    assert field(report, "overall") == "fail"
    before = summary(report)

    # Scenario 4: provenance file and __pycache__ under source_path are ignored
    src = repo_root / "pipeline" / "foo"
    write(src / ".sealed-provenance.json", "{}\n")
    pycache = src / "__pycache__"
    pycache.mkdir(parents=True, exist_ok=True)
    (pycache / "foo.cpython-312.pyc").write_bytes(b"junk")
    write(pycache / "stray.txt", "stray\n")
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert summary(report) == before
    assert by_id(report)["AC-FOO-003"]["failure_detail"]["message"] == "no characterization test"

    # Scenario 5: source_path directory removed
    shutil.rmtree(src)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "overall") == "fail"