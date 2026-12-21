# hotdocs-criterion: sha256:e322a4d2aa7a2e58ded2f449e6ce52dd0bb91cf99981b336766770e898d9fbce
import shutil
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': '',\n"
    "        'criterion_text': '',\n"
    "        'requirement_text': '',\n"
    "        'interface': '',\n"
    "        'glossary': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "    }\n"
)

PROBE_SOURCE = (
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


def characterization_source(second_passes, extra=""):
    source = (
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
        source += "    assert True\n"
    else:
        source += "    assert 1 == 2\n"
    return source + extra


def add_criterion(repo_root, n):
    comp = repo_root / "specs" / "components" / "foo"
    rid = "R-FOO-00" + str(n)
    aid = "AC-FOO-00" + str(n)
    write(
        comp / "requirements" / (rid + ".md"),
        "# " + rid + "\n\n**" + rid + "** — do_the_thing(x) MUST return x.\n",
    )
    write(
        comp / "acceptance" / (aid + ".md"),
        "# " + aid + "\n\n"
        "Covers: " + rid + "\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given a value 3\n"
        "When do_the_thing is called with it\n"
        "Then it returns 3\n"
        "```\n",
    )


def build_fixture(repo_root):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** — a thing.\n")
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: pipeline/foo/\n"
        "---\n\n"
        "# Foo\n\n## Purpose\n\nDoes the thing.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\ndo_the_thing(x)\n```\n\nReturns `x`.\n",
    )
    add_criterion(repo_root, 1)
    add_criterion(repo_root, 2)
    write(
        repo_root / "pipeline" / "foo" / "foo.py",
        "def do_the_thing(x):\n    return x\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    write(
        repo_root / "verification" / "foo" / "test_foo.py",
        characterization_source(second_passes=False),
    )


def criteria_by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def summary(report):
    return (
        sorted(
            (field(c, "id"), field(c, "result"))
            for c in field(report, "criteria")
        ),
        field(report, "interface_drift"),
        field(report, "mutation_score"),
        field(report, "overall"),
    )


def test_sealed_component_first_run(tmp_path):
    build_fixture(tmp_path)
    assert not (tmp_path / "gen" / "foo").exists()

    report = verifier_orchestrator.verify("comp-foo", tmp_path)

    crit = criteria_by_id(report)
    assert field(crit["AC-FOO-001"], "result") == "pass"
    assert field(crit["AC-FOO-002"], "result") == "fail"
    detail = crit["AC-FOO-002"].get("failure_detail") if isinstance(crit["AC-FOO-002"], dict) else getattr(crit["AC-FOO-002"], "failure_detail", None)
    assert detail
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"


def test_sealed_component_fixed_test_passes(tmp_path):
    build_fixture(tmp_path)
    write(
        tmp_path / "verification" / "foo" / "test_foo.py",
        characterization_source(second_passes=True),
    )

    report = verifier_orchestrator.verify("comp-foo", tmp_path)

    crit = criteria_by_id(report)
    assert field(crit["AC-FOO-001"], "result") == "pass"
    assert field(crit["AC-FOO-002"], "result") == "pass"
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "pass"


def build_third_criterion_fixture(repo_root):
    build_fixture(repo_root)
    add_criterion(repo_root, 3)
    write(
        repo_root / "verification" / "foo" / "test_foo.py",
        characterization_source(
            second_passes=True,
            extra="\n\ndef test_ac_foo_0031_x():\n    assert True\n",
        ),
    )


def test_sealed_component_criterion_without_test(tmp_path):
    build_third_criterion_fixture(tmp_path)

    report = verifier_orchestrator.verify("comp-foo", tmp_path)

    crit = criteria_by_id(report)
    assert field(crit["AC-FOO-001"], "result") == "pass"
    assert field(crit["AC-FOO-002"], "result") == "pass"
    third = crit["AC-FOO-003"]
    assert field(third, "result") == "fail"
    assert field(field(third, "failure_detail"), "message") == "no characterization test"
    assert field(report, "overall") == "fail"


def test_sealed_component_ignores_provenance_and_pycache(tmp_path):
    build_third_criterion_fixture(tmp_path)
    before = verifier_orchestrator.verify("comp-foo", tmp_path)

    source_dir = tmp_path / "pipeline" / "foo"
    write(
        source_dir / ".sealed-provenance.json",
        '{"owners": ["pipeline-team"], "source_sha256": "sha256:00", "verdict": "pass"}\n',
    )
    cache = source_dir / "__pycache__"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "stray.cpython-312.pyc").write_bytes(b"\x00\x01not a real pyc")
    (cache / "notes.txt").write_text("junk\n", encoding="utf-8")

    after = verifier_orchestrator.verify("comp-foo", tmp_path)

    assert summary(after) == summary(before)
    crit = criteria_by_id(after)
    assert field(crit["AC-FOO-003"], "result") == "fail"
    assert field(field(crit["AC-FOO-003"], "failure_detail"), "message") == "no characterization test"
    assert field(after, "interface_drift") is False
    assert field(after, "mutation_score") is None


def test_sealed_component_missing_source_dir(tmp_path):
    build_fixture(tmp_path)
    write(
        tmp_path / "verification" / "foo" / "test_foo.py",
        characterization_source(second_passes=True),
    )
    shutil.rmtree(tmp_path / "pipeline" / "foo")
    assert not (tmp_path / "pipeline" / "foo").exists()

    report = verifier_orchestrator.verify("comp-foo", tmp_path)

    assert field(report, "overall") == "fail"