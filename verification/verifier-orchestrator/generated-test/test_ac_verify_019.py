# hotdocs-criterion: sha256:f66c79aacb1e6f85cca8861d0d5570598391c7f8dffd1ea8105c86013d637108
import shutil
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "`" * 3


def component_md():
    return (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: pipeline/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A sealed fixture component that does the thing.\n"
    )


def library_md():
    return (
        "# Library\n"
        "\n"
        + FENCE + "\n"
        "do_the_thing(x)\n"
        + FENCE + "\n"
        "\n"
        "`do_the_thing` returns `x` plus one.\n"
    )


def requirement_md(num):
    rid = "R-FOO-" + num
    return (
        "# " + rid + "\n"
        "\n"
        "**" + rid + "** — `do_the_thing(x)` MUST return `x + 1`.\n"
    )


def acceptance_md(num):
    aid = "AC-FOO-" + num
    rid = "R-FOO-" + num
    return (
        "# " + aid + "\n"
        "\n"
        "Covers: " + rid + "\n"
        "Kind: generated-test\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given a value 1\n"
        "When do_the_thing is called with it\n"
        "Then it returns 2\n"
        + FENCE + "\n"
    )


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-' + criterion_id[3:],\n"
        "        'criterion_text': 'Given x When y Then z',\n"
        "        'requirement_text': 'req',\n"
        "        'interface': 'do_the_thing(x)',\n"
        "        'glossary': 'glossary',\n"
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
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def characterization_source(second_passes, extra_0031=False):
    src = (
        "def test_ac_foo_001_returns_value():\n"
        "    assert 1 + 1 == 2\n"
        "\n"
        "\n"
        "def test_ac_foo_001_other():\n"
        "    assert 'a' == 'a'\n"
        "\n"
        "\n"
        "def test_ac_foo_002_fails():\n"
    )
    if second_passes:
        src += "    assert True\n"
    else:
        src += "    assert 1 == 2, 'deliberately failing'\n"
    if extra_0031:
        src += (
            "\n"
            "\n"
            "def test_ac_foo_0031_x():\n"
            "    assert True\n"
        )
    return src


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(comp / "component.md", component_md())
    write(comp / "interface" / "library.md", library_md())
    for num in ("001", "002"):
        write(comp / "requirements" / ("R-FOO-" + num + ".md"), requirement_md(num))
        write(comp / "acceptance" / ("AC-FOO-" + num + ".md"), acceptance_md(num))
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** — a thing.\n")
    write(
        repo_root / "pipeline" / "foo" / "foo.py",
        "def do_the_thing(x):\n    return x + 1\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "verification" / "foo" / "test_foo.py",
        characterization_source(second_passes=False),
    )


def by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def summary(report):
    crits = by_id(report)
    out = {}
    for cid, c in crits.items():
        detail = c.get("failure_detail") if isinstance(c, dict) else getattr(c, "failure_detail", None)
        msg = None
        if detail:
            msg = field(detail, "message")
        out[cid] = (field(c, "result"), msg)
    return (
        out,
        field(report, "overall"),
        field(report, "interface_drift"),
        list(field(report, "interface_drift_findings")),
        field(report, "mutation_score"),
    )


def test_sealed_component_verified_by_characterization_tests(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    assert not (repo_root / "gen" / "foo").exists()

    # Scenario 1: one passing criterion, one failing.
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crits = by_id(report)
    assert field(crits["AC-FOO-001"], "result") == "pass"
    assert field(crits["AC-FOO-002"], "result") == "fail"
    c2 = crits["AC-FOO-002"]
    detail = c2.get("failure_detail") if isinstance(c2, dict) else getattr(c2, "failure_detail", None)
    assert detail, "failed criterion must carry a failure_detail"
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"

    # Scenario 2: fix AC-FOO-002's test.
    write(
        repo_root / "verification" / "foo" / "test_foo.py",
        characterization_source(second_passes=True),
    )
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crits = by_id(report)
    assert field(crits["AC-FOO-001"], "result") == "pass"
    assert field(crits["AC-FOO-002"], "result") == "pass"
    assert field(report, "overall") == "pass"

    # Scenario 3: a third criterion with no matching test function.
    comp = repo_root / "specs" / "components" / "foo"
    write(comp / "requirements" / "R-FOO-003.md", requirement_md("003"))
    write(comp / "acceptance" / "AC-FOO-003.md", acceptance_md("003"))
    write(
        repo_root / "verification" / "foo" / "test_foo.py",
        characterization_source(second_passes=True, extra_0031=True),
    )
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crits = by_id(report)
    c3 = crits["AC-FOO-003"]
    assert field(c3, "result") == "fail"
    detail3 = c3.get("failure_detail") if isinstance(c3, dict) else getattr(c3, "failure_detail", None)
    assert detail3, "AC-FOO-003 must carry a failure_detail"
    assert field(detail3, "message") == "no characterization test"
    assert field(crits["AC-FOO-001"], "result") == "pass"
    assert field(crits["AC-FOO-002"], "result") == "pass"
    assert field(report, "overall") == "fail"
    before = summary(report)

    # Scenario 4: provenance manifest and __pycache__ are ignored.
    write(
        repo_root / "pipeline" / "foo" / ".sealed-provenance.json",
        '{"owners": ["pipeline-team"], "source_sha256": "sha256:00", "verdict": "pass"}\n',
    )
    pycache = repo_root / "pipeline" / "foo" / "__pycache__"
    pycache.mkdir(parents=True, exist_ok=True)
    (pycache / ("foo.cpython-" + str(sys.version_info[0]) + str(sys.version_info[1]) + ".pyc")).write_bytes(
        b"\x00\x01garbage-bytecode\xff"
    )
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    after = summary(report)
    assert after == before

    # Scenario 5: the source directory is removed.
    shutil.rmtree(repo_root / "pipeline" / "foo")
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "overall") == "fail"