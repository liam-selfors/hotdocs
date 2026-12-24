# hotdocs-criterion: sha256:2149bdaa1b13bf9f1a01aca8f8ab7e433ba3ad3f1b79551689efbc423dca5574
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
    "        'covers': 'R-' + criterion_id[3:],\n"
    "        'criterion_text': 'Given a value When do_the_thing runs Then it returns it',\n"
    "        'requirement_text': 'do_the_thing MUST return its argument.',\n"
    "        'interface': '# Library\\n\\n```\\ndo_the_thing(x) -> int\\n```\\n',\n"
    "        'glossary': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
)


def write_criterion(repo_root, number):
    comp = repo_root / "specs" / "components" / "foo"
    req_id = "R-FOO-" + number
    ac_id = "AC-FOO-" + number
    write(
        comp / "requirements" / (req_id + ".md"),
        "# " + req_id + "\n\n"
        "**" + req_id + "** — `do_the_thing(x)` MUST return `x` (case " + number + ").\n",
    )
    write(
        comp / "acceptance" / (ac_id + ".md"),
        "# " + ac_id + "\n\n"
        "Covers: " + req_id + "\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given a value 3\n"
        "When do_the_thing is called with it\n"
        "Then it returns 3\n"
        "```\n",
    )


def characterization_source(second_passes, extra=""):
    second_body = "    assert 1 == 1\n" if second_passes else "    assert 1 == 2\n"
    return (
        "def test_ac_foo_001_returns_value():\n"
        "    assert 1 == 1\n"
        "\n\n"
        "def test_ac_foo_001_other():\n"
        "    assert 2 == 2\n"
        "\n\n"
        "def test_ac_foo_002_fails():\n"
        + second_body
        + extra
    )


def build_fixture(repo_root, second_passes=False, third=False):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
        "do_the_thing(x) -> int\n"
        "```\n\n"
        "`do_the_thing` returns `x`.\n",
    )
    write_criterion(repo_root, "001")
    write_criterion(repo_root, "002")
    extra = ""
    if third:
        write_criterion(repo_root, "003")
        extra = "\n\ndef test_ac_foo_0031_x():\n    assert 3 == 3\n"
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Foo** — a thing.\n")
    write(
        repo_root / "pipeline" / "foo" / "foo.py",
        "def do_the_thing(x):\n    return x\n",
    )
    write(
        repo_root / "verification" / "foo" / "test_foo.py",
        characterization_source(second_passes, extra),
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    return repo_root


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


def test_sealed_component_initial_verdict(tmp_path):
    repo_root = build_fixture(tmp_path)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crits = criteria_by_id(report)
    assert field(crits["AC-FOO-001"], "result") == "pass"
    assert field(crits["AC-FOO-002"], "result") == "fail"
    detail = crits["AC-FOO-002"].get("failure_detail") if isinstance(
        crits["AC-FOO-002"], dict
    ) else getattr(crits["AC-FOO-002"], "failure_detail", None)
    assert detail
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"


def test_sealed_component_fixed_test_passes(tmp_path):
    repo_root = build_fixture(tmp_path, second_passes=True)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crits = criteria_by_id(report)
    assert field(crits["AC-FOO-001"], "result") == "pass"
    assert field(crits["AC-FOO-002"], "result") == "pass"
    assert field(report, "overall") == "pass"


def test_sealed_component_criterion_without_test(tmp_path):
    repo_root = build_fixture(tmp_path, second_passes=True, third=True)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crits = criteria_by_id(report)
    third = crits["AC-FOO-003"]
    assert field(third, "result") == "fail"
    detail = field(third, "failure_detail")
    assert field(detail, "message") == "no characterization test"
    assert field(crits["AC-FOO-001"], "result") == "pass"
    assert field(crits["AC-FOO-002"], "result") == "pass"
    assert field(report, "overall") == "fail"


def test_sealed_component_ignores_provenance_and_pycache(tmp_path):
    for passes in (False, True):
        repo_root = tmp_path / ("repo_" + str(passes))
        repo_root.mkdir()
        build_fixture(repo_root, second_passes=passes)
        before = summary(verifier_orchestrator.verify("comp-foo", repo_root))
        src = repo_root / "pipeline" / "foo"
        write(
            src / ".sealed-provenance.json",
            '{"owners": ["pipeline-team"], "source_sha256": "sha256:'
            + "0" * 64
            + '", "verdict": "pass"}\n',
        )
        cache = src / "__pycache__"
        cache.mkdir(parents=True, exist_ok=True)
        (cache / "foo.cpython-312.pyc").write_bytes(b"\x00\x01garbage\xff")
        write(cache / "junk.py", "def do_the_thing(a, b, c):\n    return a\n")
        after = summary(verifier_orchestrator.verify("comp-foo", repo_root))
        assert after == before


def test_sealed_component_missing_source_dir_fails(tmp_path):
    repo_root = build_fixture(tmp_path, second_passes=True)
    shutil.rmtree(repo_root / "pipeline" / "foo")
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "overall") == "fail"