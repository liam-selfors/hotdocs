# hotdocs-criterion: sha256:e8a1ee2ee7096dff8f5d117edb59a0ec0804373fcc6f887ee99d46075173f1c5
import json
import shutil
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


COMPONENT_MD = (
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
    "Does the thing.\n"
)

LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "do_the_thing(x)\n"
    "```\n"
    "\n"
    "`do_the_thing` returns its argument plus one.\n"
)

FOO_PY = (
    "def do_the_thing(x):\n"
    "    return x + 1\n"
)


def requirement_text(rid):
    return (
        "# " + rid + "\n"
        "\n"
        "**" + rid + "** — `do_the_thing(x)` MUST return `x + 1`.\n"
    )


def acceptance_text(acid, rid):
    return (
        "# " + acid + "\n"
        "\n"
        "Covers: " + rid + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the number 1\n"
        "When do_the_thing is called with it\n"
        "Then it returns 2\n"
        "```\n"
    )


def characterization_source(fixed_002=False, with_0031=False):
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
    if fixed_002:
        src += "    assert True\n"
    else:
        src += "    assert 1 == 2\n"
    if with_0031:
        src += (
            "\n"
            "\n"
            "def test_ac_foo_0031_x():\n"
            "    assert True\n"
        )
    return src


def build_fixture(repo_root, fixed_002=False, with_003=False):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** — a thing.\n")
    comp = repo_root / "specs" / "components" / "foo"
    write(comp / "component.md", COMPONENT_MD)
    write(comp / "interface" / "library.md", LIBRARY_MD)
    ids = [("AC-FOO-001", "R-FOO-001"), ("AC-FOO-002", "R-FOO-002")]
    if with_003:
        ids.append(("AC-FOO-003", "R-FOO-003"))
    for acid, rid in ids:
        write(comp / "requirements" / (rid + ".md"), requirement_text(rid))
        write(comp / "acceptance" / (acid + ".md"), acceptance_text(acid, rid))
    write(repo_root / "pipeline" / "foo" / "foo.py", FOO_PY)
    write(
        repo_root / "verification" / "foo" / "test_foo.py",
        characterization_source(fixed_002=fixed_002, with_0031=with_003),
    )


def criterion(report, cid):
    matches = [c for c in field(report, "criteria") if field(c, "id") == cid]
    assert len(matches) == 1, (cid, field(report, "criteria"))
    return matches[0]


def summary(report):
    out = []
    for c in field(report, "criteria"):
        detail = c.get("failure_detail") if isinstance(c, dict) else getattr(c, "failure_detail", None)
        message = None
        if detail is not None:
            message = field(detail, "message")
        out.append((field(c, "id"), field(c, "result"), message))
    return (
        sorted(out),
        field(report, "interface_drift"),
        list(field(report, "interface_drift_findings")),
        field(report, "mutation_score"),
        field(report, "overall"),
    )


def test_sealed_component_first_scenario(tmp_path):
    repo_root = tmp_path / "repo"
    build_fixture(repo_root)
    assert not (repo_root / "gen" / "foo").exists()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    c1 = criterion(report, "AC-FOO-001")
    assert field(c1, "result") == "pass"
    c2 = criterion(report, "AC-FOO-002")
    assert field(c2, "result") == "fail"
    detail = c2.get("failure_detail") if isinstance(c2, dict) else getattr(c2, "failure_detail", None)
    assert detail is not None
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "fail"


def test_sealed_component_fixed_test_passes(tmp_path):
    repo_root = tmp_path / "repo"
    build_fixture(repo_root)
    first = verifier_orchestrator.verify("comp-foo", repo_root)
    assert field(first, "overall") == "fail"

    write(
        repo_root / "verification" / "foo" / "test_foo.py",
        characterization_source(fixed_002=True),
    )
    report = verifier_orchestrator.verify("comp-foo", repo_root)

    assert field(criterion(report, "AC-FOO-001"), "result") == "pass"
    assert field(criterion(report, "AC-FOO-002"), "result") == "pass"
    assert field(report, "interface_drift") is False
    assert field(report, "mutation_score") is None
    assert field(report, "overall") == "pass"


def test_sealed_component_criterion_without_test(tmp_path):
    repo_root = tmp_path / "repo"
    build_fixture(repo_root, fixed_002=True, with_003=True)
    src = (repo_root / "verification" / "foo" / "test_foo.py").read_text(encoding="utf-8")
    assert "def test_ac_foo_0031_x" in src

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    c3 = criterion(report, "AC-FOO-003")
    assert field(c3, "result") == "fail"
    detail = c3.get("failure_detail") if isinstance(c3, dict) else getattr(c3, "failure_detail", None)
    assert detail is not None
    assert field(detail, "message") == "no characterization test"
    assert field(criterion(report, "AC-FOO-001"), "result") == "pass"
    assert field(criterion(report, "AC-FOO-002"), "result") == "pass"
    assert field(report, "overall") == "fail"


def test_sealed_component_ignores_provenance_and_pycache(tmp_path):
    repo_root = tmp_path / "repo"
    build_fixture(repo_root)
    before = verifier_orchestrator.verify("comp-foo", repo_root)

    source = repo_root / "pipeline" / "foo"
    write(
        source / ".sealed-provenance.json",
        json.dumps({"owners": ["team-foo"], "source_sha256": "sha256:" + "0" * 64, "verdict": "pass"}),
    )
    pycache = source / "__pycache__"
    pycache.mkdir(parents=True, exist_ok=True)
    (pycache / "foo.cpython-312.pyc").write_bytes(b"\x00\x01not really bytecode\xff")
    write(pycache / "extra.py", "def do_the_thing():\n    return 0\n")

    after = verifier_orchestrator.verify("comp-foo", repo_root)

    assert summary(after) == summary(before)
    assert field(after, "interface_drift") is False
    assert field(after, "overall") == "fail"


def test_sealed_component_missing_source_directory(tmp_path):
    repo_root = tmp_path / "repo"
    build_fixture(repo_root, fixed_002=True)
    shutil.rmtree(repo_root / "pipeline" / "foo")
    assert not (repo_root / "pipeline" / "foo").exists()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    assert field(report, "overall") == "fail"