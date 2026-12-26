# hotdocs-criterion: sha256:e596206af71ca7e90b8be3d8eba716b403aac8d62450b94281cc17627b992134
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


SLUG = "foo"
COMPONENT_ID = "comp-foo"
CRITERION_ID = "AC-FOO-001"

DRIVER_MISUSE_LINE = (
    '    raise DriverMisuse("browser driver: Element has no drag; '
    'see specs/architecture/test-driver-browser.md")\n'
)
ATTRIBUTE_ERROR_LINE = (
    "    raise AttributeError(\"'Element' object has no attribute 'drag'\")\n"
)

BUNDLE = {
    "component_id": COMPONENT_ID,
    "criterion_id": CRITERION_ID,
    "covers": "R-FOO-001",
    "criterion_text": "Given foo\nWhen run() is called\nThen it returns 1",
    "requirement_text": "R-FOO-001: run() MUST return 1.",
    "interface": "# Library\n\n```\nrun()\n```\n",
    "glossary": "# Glossary\n",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_line():
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: BUNDLE[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload).hexdigest()


def committed_test_path(repo_root):
    return repo_root / "verification" / SLUG / "generated-test" / "test_ac_foo_001.py"


def build_fixture(repo_root, raise_line):
    comp = repo_root / "specs" / "components" / SLUG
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
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — `run()` MUST return 1.\n",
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
        "Given foo\n"
        "When run() is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "Foo returns one.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")

    write(repo_root / "gen" / SLUG / "foo.py", "def run():\n    return 1\n")

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
    )

    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {" + repr("ok") + ": self.ok, " + repr("findings") + ": list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n",
    )

    write(
        committed_test_path(repo_root),
        header_line() + "\n"
        "class DriverMisuse(AttributeError):\n"
        "    pass\n"
        "\n"
        "\n"
        "def test_drag():\n"
        + raise_line,
    )


def find_criterion(report, criterion_id):
    for c in field(report, "criteria"):
        if field(c, "id") == criterion_id:
            return c
    raise AssertionError("criterion " + criterion_id + " missing from report")


def test_driver_misuse_is_test_fault_and_discarded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, DRIVER_MISUSE_LINE)
    assert committed_test_path(repo_root).is_file()

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    c = find_criterion(report, CRITERION_ID)
    assert field(c, "result") == "fail"
    assert field(c, "failure_origin") == "test"
    assert not committed_test_path(repo_root).exists()
    assert field(report, "overall") == "fail"


def test_plain_attribute_error_is_implementation_fault_and_kept(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, ATTRIBUTE_ERROR_LINE)
    assert committed_test_path(repo_root).is_file()

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    c = find_criterion(report, CRITERION_ID)
    assert field(c, "failure_origin") == "implementation"
    assert committed_test_path(repo_root).is_file()