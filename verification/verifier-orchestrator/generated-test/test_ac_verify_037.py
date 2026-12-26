# hotdocs-criterion: sha256:bf77e0f4b36d8da4ad2bf526fe14322f9562ef1b08ffa0633d00b64f2d6a940c
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_FIELDS = {
    "criterion_text": "Given the module foo\nWhen run() is called\nThen it returns 1",
    "requirement_text": "**R-FOO-001** - `run()` MUST return 1.",
    "interface": "# Library\n\n```\nrun()\n```",
    "glossary": "# Glossary",
    "testing": "",
}


def header_line():
    payload = {k: BUNDLE_FIELDS[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")}
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': " + repr(BUNDLE_FIELDS["criterion_text"]) + ",\n"
        "        'requirement_text': " + repr(BUNDLE_FIELDS["requirement_text"]) + ",\n"
        "        'interface': " + repr(BUNDLE_FIELDS["interface"]) + ",\n"
        "        'glossary': " + repr(BUNDLE_FIELDS["glossary"]) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(BUNDLE_FIELDS["testing"]) + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source():
    return (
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


def committed_test_source(raise_line):
    return (
        header_line() + "\n"
        "\n"
        "\n"
        "class DriverMisuse(AttributeError):\n"
        "    pass\n"
        "\n"
        "\n"
        "def test_drag():\n"
        "    " + raise_line + "\n"
    )


def build_fixture(repo_root, raise_line):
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
        "Returns one.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** - `run()` MUST return 1.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nrun()\n```\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the module foo\n"
        "When run() is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "Foo returns one.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    committed = repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
    write(committed, committed_test_source(raise_line))
    return committed


def criterion(report, cid):
    for c in field(report, "criteria"):
        if field(c, "id") == cid:
            return c
    raise AssertionError("criterion " + cid + " not in report")


def test_driver_misuse_is_test_origin_and_discards_committed_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    raise_line = (
        "raise DriverMisuse("
        + repr("browser driver: Element has no drag; see specs/architecture/test-driver-browser.md")
        + ")"
    )
    committed = build_fixture(repo_root, raise_line)
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    c = criterion(report, "AC-FOO-001")
    assert field(c, "result") == "fail"
    assert field(c, "failure_origin") == "test"
    assert not committed.exists()
    assert field(report, "overall") == "fail"


def test_plain_attribute_error_is_implementation_origin_and_keeps_committed_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    raise_line = "raise AttributeError(" + repr("'Element' object has no attribute 'drag'") + ")"
    committed = build_fixture(repo_root, raise_line)
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    c = criterion(report, "AC-FOO-001")
    assert field(c, "result") == "fail"
    assert field(c, "failure_origin") == "implementation"
    assert committed.is_file()