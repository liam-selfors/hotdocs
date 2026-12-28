# hotdocs-criterion: sha256:d1790b3cc50f795b3c40b54f1793f4b5b9845378fad40e1b2ff5edbde971befa
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


CRITERION_TEXT = (
    "Given the fixture component\n"
    "When run is invoked\n"
    "Then it returns 1\n"
)
REQUIREMENT_TEXT = "R-FOO-001: run() MUST return 1."
INTERFACE_TEXT = "# Library\n\n```\nrun()\n```\n\n`run()` returns 1."
GLOSSARY_TEXT = "# Glossary"
TESTING_TEXT = ""

DRIVER_MISUSE_MESSAGE = (
    "browser driver: Element has no drag; see specs/architecture/test-driver-browser.md"
)
PLAIN_ATTRIBUTE_MESSAGE = "'Element' object has no attribute 'drag'"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_line():
    bundle = {
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "testing": TESTING_TEXT,
    }
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': " + repr(CRITERION_TEXT) + ",\n"
        "        'requirement_text': " + repr(REQUIREMENT_TEXT) + ",\n"
        "        'interface': " + repr(INTERFACE_TEXT) + ",\n"
        "        'glossary': " + repr(GLOSSARY_TEXT) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(TESTING_TEXT) + ",\n"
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


def committed_test_source(raise_expr):
    return (
        header_line() + "\n"
        "\n"
        "\n"
        "class DriverMisuse(AttributeError):\n"
        "    pass\n"
        "\n"
        "\n"
        "def test_drag_element():\n"
        "    raise " + raise_expr + "\n"
    )


def build_fixture(repo_root, raise_expr):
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
        "# R-FOO-001\n\n**R-FOO-001** — `run()` MUST return 1.\n",
    )
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        + CRITERION_TEXT
        + "```\n",
    )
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
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")
    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    committed = repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
    write(committed, committed_test_source(raise_expr))
    return committed


def criterion_entry(report, criterion_id):
    entries = [c for c in field(report, "criteria") if field(c, "id") == criterion_id]
    assert len(entries) == 1, field(report, "criteria")
    return entries[0]


def test_driver_misuse_is_a_test_failure_and_discards_committed_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = build_fixture(
        repo_root, "DriverMisuse(" + repr(DRIVER_MISUSE_MESSAGE) + ")"
    )
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    entry = criterion_entry(report, "AC-FOO-001")
    assert field(entry, "result") == "fail", entry
    assert field(entry, "failure_origin") == "test", entry
    assert not committed.exists()
    assert field(report, "overall") == "fail"


def test_plain_attribute_error_is_an_implementation_failure_and_keeps_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = build_fixture(
        repo_root, "AttributeError(" + repr(PLAIN_ATTRIBUTE_MESSAGE) + ")"
    )
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    entry = criterion_entry(report, "AC-FOO-001")
    assert field(entry, "result") == "fail", entry
    assert field(entry, "failure_origin") == "implementation", entry
    assert committed.is_file()