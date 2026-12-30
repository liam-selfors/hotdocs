# hotdocs-criterion: sha256:1a17fdb32c709aaa118fe48435e08d98ec9d0c09cd966192ef9e155be3ffeef9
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


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-' + criterion_id[3:],\n"
        "        'criterion_text': 'Given x When y Then z',\n"
        "        'requirement_text': 'requirement',\n"
        "        'interface': 'do_the_thing(x)',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def add_criterion(repo_root, number):
    comp = Path(repo_root) / "specs" / "components" / "foo"
    rid = "R-FOO-" + number
    aid = "AC-FOO-" + number
    write(
        comp / "requirements" / (rid + ".md"),
        "# " + rid + "\n\n**" + rid + "** — `do_the_thing(x)` MUST return x plus one.\n",
    )
    write(
        comp / "acceptance" / (aid + ".md"),
        "# " + aid + "\n\n"
        "Covers: " + rid + "\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given x is 1\n"
        "When do_the_thing is invoked with 1\n"
        "Then it returns 2\n"
        "```\n",
    )


def characterization_source(fail_002, with_0031=False):
    text = (
        "def test_ac_foo_001_returns_value():\n"
        "    assert 1 + 1 == 2\n"
        "\n"
        "\n"
        "def test_ac_foo_001_other():\n"
        "    assert 'a' * 2 == 'aa'\n"
        "\n"
        "\n"
        "def test_ac_foo_002_fails():\n"
    )
    if fail_002:
        text += "    assert 1 == 2\n"
    else:
        text += "    assert 2 == 2\n"
    if with_0031:
        text += (
            "\n"
            "\n"
            "def test_ac_foo_0031_x():\n"
            "    assert True\n"
        )
    return text


def build_fixture(repo_root):
    repo_root = Path(repo_root)
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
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
        "Returns x plus one.\n",
    )
    add_criterion(repo_root, "001")
    add_criterion(repo_root, "002")
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** — what foo does.\n")
    write(
        repo_root / "pipeline" / "foo" / "foo.py",
        "def do_the_thing(x):\n"
        "    return x + 1\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(
        repo_root / "verification" / "foo" / "test_foo.py",
        characterization_source(fail_002=True),
    )
    return repo_root


def criteria_by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def detail_message(criterion):
    if isinstance(criterion, dict):
        detail = criterion.get("failure_detail")
    else:
        detail = getattr(criterion, "failure_detail", None)
    if detail is None:
        return None
    return field(detail, "message")


def summarize(report):
    rows = sorted(
        (field(c, "id"), field(c, "result"), detail_message(c))
        for c in field(report, "criteria")
    )
    return {
        "criteria": rows,
        "interface_drift": field(report, "interface_drift"),
        "interface_drift_findings": list(field(report, "interface_drift_findings")),
        "mutation_score": field(report, "mutation_score"),
        "overall": field(report, "overall"),
    }


def test_sealed_component_verified_by_characterization_tests(tmp_path):
    repo_root = build_fixture(tmp_path / "repo")
    assert not (repo_root / "gen" / "foo").exists()

    # Scenario 1: one criterion passes, one fails.
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crits = criteria_by_id(report)
    assert set(crits) == {"AC-FOO-001", "AC-FOO-002"}
    assert field(crits["AC-FOO-001"], "result") == "pass"
    assert field(crits["AC-FOO-002"], "result") == "fail"
    c2 = crits["AC-FOO-002"]
    detail = c2.get("failure_detail") if isinstance(c2, dict) else getattr(c2, "failure_detail", None)
    assert detail is not None
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"

    # Scenario 2: AC-FOO-002's test fixed.
    write(
        repo_root / "verification" / "foo" / "test_foo.py",
        characterization_source(fail_002=False),
    )
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crits = criteria_by_id(report)
    assert field(crits["AC-FOO-001"], "result") == "pass"
    assert field(crits["AC-FOO-002"], "result") == "pass"
    assert field(report, "overall") == "pass"

    # Scenario 3: AC-FOO-003 with no matching test; test_ac_foo_0031_x does not count.
    add_criterion(repo_root, "003")
    write(
        repo_root / "verification" / "foo" / "test_foo.py",
        characterization_source(fail_002=False, with_0031=True),
    )
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    crits = criteria_by_id(report)
    assert field(crits["AC-FOO-003"], "result") == "fail"
    assert detail_message(crits["AC-FOO-003"]) == "no characterization test"
    assert field(crits["AC-FOO-001"], "result") == "pass"
    assert field(crits["AC-FOO-002"], "result") == "pass"
    assert field(report, "overall") == "fail"
    before = summarize(report)

    # Scenario 4: provenance manifest and __pycache__ are ignored.
    src = repo_root / "pipeline" / "foo"
    write(
        src / ".sealed-provenance.json",
        json.dumps({"owners": ["team-a"], "source_sha256": "sha256:" + "0" * 64, "verdict": "pass"}),
    )
    pycache = src / "__pycache__"
    pycache.mkdir(parents=True, exist_ok=True)
    (pycache / "foo.cpython-312.pyc").write_bytes(b"\x00\x01not really bytecode\xff")
    write(
        pycache / "stray.py",
        "def do_the_thing(a, b):\n"
        "    return a\n",
    )
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert summarize(report) == before

    # Scenario 5: source directory removed -> overall fail, no exception.
    shutil.rmtree(src)
    report = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(report, "overall") == "fail"