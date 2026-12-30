# hotdocs-criterion: sha256:86193498bfbaf7cce3f829916efaf4fe228a44431ba0bcb7bd3c32d88251f5e9
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


DRIVER_MESSAGE = "browser driver: Element has no drag; see specs/architecture/test-driver-browser.md"
PLAIN_MESSAGE = "'Element' object has no attribute 'drag'"

CRITERION_TEXT = (
    "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
    "```gherkin\nGiven the foo module\nWhen run is called\nThen it returns 1\n```"
)
REQUIREMENT_TEXT = "# R-FOO-001\n\n**R-FOO-001** \u2014 `run()` MUST return 1."
INTERFACE_TEXT = "# Library\n\n```\nrun() -> int\n```"
GLOSSARY_TEXT = "# Glossary\n\n- **Foo** \u2014 a fixture term."
TESTING_TEXT = ""


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def bundle_hash():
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
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    base = {
        "covers": "R-FOO-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": TESTING_TEXT,
        "fixtures": {},
    }
    return (
        "BASE = " + repr(base) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = dict(BASE)\n"
        "    bundle['component_id'] = component_id\n"
        "    bundle['criterion_id'] = criterion_id\n"
        "    return bundle\n"
    )


def probe_source():
    return (
        "class _ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': True, 'findings': []}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _ProbeReport()\n"
    )


def committed_test_source(raise_expr):
    return (
        "# hotdocs-criterion: sha256:" + bundle_hash() + "\n"
        "\n"
        "\n"
        "class DriverMisuse(AttributeError):\n"
        "    pass\n"
        "\n"
        "\n"
        "def test_ac_foo_001():\n"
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
        "owners: [fixture-team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(comp / "requirements" / "R-FOO-001.md", REQUIREMENT_TEXT + "\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(comp / "acceptance" / "AC-FOO-001.md", CRITERION_TEXT + "\n")
    write(comp / "constraints.md", "No constraints.\n")
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "### CS-FOO-001\n"
        "\n"
        "Covers: P-FOO\n"
        "Kind: llm-judge\n"
        "\n"
        "Given foo\n"
        "When it runs\n"
        "Then it works\n",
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


def find_criterion(report, criterion_id):
    for c in field(report, "criteria"):
        if field(c, "id") == criterion_id:
            return c
    raise AssertionError("criterion " + criterion_id + " missing from report")


def test_driver_misuse_fails_as_test_and_discards_committed_file(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = build_fixture(repo_root, "DriverMisuse(" + repr(DRIVER_MESSAGE) + ")")
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    crit = find_criterion(report, "AC-FOO-001")
    assert field(crit, "result") == "fail"
    assert field(crit, "failure_origin") == "test"
    assert not committed.exists()
    assert field(report, "overall") == "fail"


def test_plain_attribute_error_fails_as_implementation_and_keeps_file(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = build_fixture(repo_root, "AttributeError(" + repr(PLAIN_MESSAGE) + ")")
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    crit = find_criterion(report, "AC-FOO-001")
    assert field(crit, "result") == "fail"
    assert field(crit, "failure_origin") == "implementation"
    assert committed.is_file()