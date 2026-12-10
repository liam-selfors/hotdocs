# hotdocs-criterion: sha256:888e6fa0f2d8decd818d51d2b67e854520d5e5164d5a4a1619726c47e5ed284b
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


CRITERION_TEXT = (
    "Given the foo module\n"
    "When run() is called\n"
    "Then it returns 1\n"
)
REQUIREMENT_TEXT = "**R-FOO-001** - run() MUST return 1."
INTERFACE_TEXT = "# Library\n\n```\nrun() -> int\n```"
GLOSSARY_TEXT = "# Glossary\n\nNothing here."
TESTING_TEXT = ""

BUNDLE = {
    "component_id": "comp-foo",
    "criterion_id": "AC-FOO-001",
    "covers": "R-FOO-001",
    "criterion_text": CRITERION_TEXT,
    "requirement_text": REQUIREMENT_TEXT,
    "interface": INTERFACE_TEXT,
    "glossary": GLOSSARY_TEXT,
    "dependency_interfaces": {},
    "testing": TESTING_TEXT,
}

DRIVER_MISUSE_MESSAGE = (
    "browser driver: Element has no drag; see specs/architecture/test-driver-browser.md"
)
ATTRIBUTE_ERROR_MESSAGE = "'Element' object has no attribute 'drag'"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def header_line():
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: BUNDLE[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return "# hotdocs-criterion: sha256:" + digest + "\n"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n"
    )


def probe_source():
    return (
        "class _ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _ProbeReport()\n"
    )


def committed_test_source(driver_misuse):
    if driver_misuse:
        body = (
            "class DriverMisuse(AttributeError): pass\n"
            "\n"
            "\n"
            "def test_drag():\n"
            "    raise DriverMisuse(" + repr(DRIVER_MISUSE_MESSAGE) + ")\n"
        )
    else:
        body = (
            "class DriverMisuse(AttributeError): pass\n"
            "\n"
            "\n"
            "def test_drag():\n"
            "    raise AttributeError(" + repr(ATTRIBUTE_ERROR_MESSAGE) + ")\n"
        )
    return header_line() + body


def build_fixture(repo_root, driver_misuse):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-foo]\n"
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
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n" + REQUIREMENT_TEXT + "\n",
    )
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
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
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

    committed = (
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
    )
    write(committed, committed_test_source(driver_misuse))
    return committed


def find_criterion(report, criterion_id):
    for entry in field(report, "criteria"):
        if field(entry, "id") == criterion_id:
            return entry
    raise AssertionError("criterion " + criterion_id + " not in report")


def test_driver_misuse_is_a_test_failure_and_discards_the_committed_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = build_fixture(repo_root, driver_misuse=True)
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    crit = find_criterion(report, "AC-FOO-001")
    assert field(crit, "result") == "fail"
    assert field(crit, "failure_origin") == "test"
    assert not committed.exists()
    assert field(report, "overall") == "fail"


def test_plain_attribute_error_is_an_implementation_failure_and_keeps_the_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = build_fixture(repo_root, driver_misuse=False)
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    crit = find_criterion(report, "AC-FOO-001")
    assert field(crit, "result") == "fail"
    assert field(crit, "failure_origin") == "implementation"
    assert committed.exists()