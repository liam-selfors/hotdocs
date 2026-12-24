# hotdocs-criterion: sha256:e176bd973f3e9b81de48e447a7aa689a49b1259badebe473748ec2a938f07a2f
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


CRITERION_TEXT = (
    "Given a fixture component foo\n"
    "When run is invoked\n"
    "Then it returns 1\n"
)
REQUIREMENT_TEXT = "R-FOO-001: run() MUST return 1."
INTERFACE_TEXT = "# Library\n\n```\nrun()\n```\n"
GLOSSARY_TEXT = "# Glossary\n"
TESTING_TEXT = ""

DRIVER_MISUSE_TEST = (
    "class DriverMisuse(AttributeError):\n"
    "    pass\n"
    "\n"
    "\n"
    "def test_drag():\n"
    "    raise DriverMisuse("
    + repr("browser driver: Element has no drag; see specs/architecture/test-driver-browser.md")
    + ")\n"
)

PLAIN_ATTRIBUTE_ERROR_TEST = (
    "def test_drag():\n"
    "    raise AttributeError("
    + repr("'Element' object has no attribute 'drag'")
    + ")\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_dict():
    return {
        "component_id": "comp-foo",
        "criterion_id": "AC-FOO-001",
        "covers": "R-FOO-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": TESTING_TEXT,
        "fixtures": {},
    }


def header_line():
    bundle = bundle_dict()
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return "# hotdocs-criterion: sha256:" + digest


def build_fixture(repo_root, test_body):
    comp = repo_root / "specs" / "components" / "foo"

    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Returns one.\n",
    )

    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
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
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** — `run()` MUST return 1.\n",
    )

    write(comp / "interface" / "library.md", INTERFACE_TEXT)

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

    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return " + repr(bundle_dict()) + "\n",
    )

    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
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
        "    return _ProbeReport()\n",
    )

    committed = (
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
    )
    write(committed, header_line() + "\n" + test_body)
    return committed


def find_criterion(report, criterion_id):
    for c in field(report, "criteria"):
        if field(c, "id") == criterion_id:
            return c
    raise AssertionError("criterion " + criterion_id + " not in report")


def test_driver_misuse_fails_as_test_origin_and_discards_committed_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = build_fixture(repo_root, DRIVER_MISUSE_TEST)
    assert committed.exists()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    c = find_criterion(report, "AC-FOO-001")
    assert field(c, "result") == "fail"
    assert field(c, "failure_origin") == "test"
    assert not committed.exists()
    assert field(report, "overall") == "fail"


def test_plain_attribute_error_fails_as_implementation_and_keeps_committed_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = build_fixture(repo_root, PLAIN_ATTRIBUTE_ERROR_TEST)
    assert committed.exists()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    c = find_criterion(report, "AC-FOO-001")
    assert field(c, "result") == "fail"
    assert field(c, "failure_origin") == "implementation"
    assert committed.exists()