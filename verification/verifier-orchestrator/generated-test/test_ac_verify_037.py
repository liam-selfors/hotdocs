# hotdocs-criterion: sha256:3af95d8d39bf7fd6264dcf4eb0478be255e01a5c8dc1a79ce3058b2f194437b6
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


DRIVER_MISUSE_MESSAGE = (
    "browser driver: Element has no drag; see specs/architecture/test-driver-browser.md"
)
ATTRIBUTE_ERROR_MESSAGE = "'Element' object has no attribute 'drag'"

CRITERION_TEXT = (
    "Given comp-foo with run() returning 1\n"
    "When run() is called\n"
    "Then it returns 1"
)
REQUIREMENT_TEXT = "**R-FOO-001** \u2014 `run()` MUST return 1."
INTERFACE_TEXT = "# Library\n\n```\nrun()\n```"
GLOSSARY_TEXT = "# Glossary\n\n- **Foo** \u2014 a fixture term."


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
        "testing": "",
        "fixtures": {},
    }


def header_line(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return "# hotdocs-criterion: sha256:" + digest


def committed_path(repo_root):
    return repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"


def build_fixture(repo_root, raise_expr):
    repo_root.mkdir(parents=True, exist_ok=True)
    bundle = bundle_dict()

    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")

    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Foo runs.\n",
    )

    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n" + REQUIREMENT_TEXT + "\n",
    )
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n" + CRITERION_TEXT + "\n```\n",
    )

    # Code under test, exactly as the criterion states.
    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")

    # spec-bundle-assembler stand-in with a known bundle.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
    )

    # test-probe stand-in: always ok, no findings.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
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
        "    return ProbeReport()\n",
    )

    # Committed generated test with a correct header, so it is reused.
    write(
        committed_path(repo_root),
        header_line(bundle) + "\n"
        "import foo\n"
        "\n"
        "\n"
        "class DriverMisuse(AttributeError):\n"
        "    pass\n"
        "\n"
        "\n"
        "def test_run():\n"
        "    assert foo.run() == 1\n"
        "    raise " + raise_expr + "\n",
    )


def criterion(report, criterion_id):
    entries = [c for c in field(report, "criteria") if field(c, "id") == criterion_id]
    assert len(entries) == 1, field(report, "criteria")
    return entries[0]


def test_driver_misuse_is_test_origin_and_discarded(tmp_path):
    repo_root = (tmp_path / "misuse").resolve()
    build_fixture(repo_root, "DriverMisuse(" + repr(DRIVER_MISUSE_MESSAGE) + ")")
    assert committed_path(repo_root).is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    c = criterion(report, "AC-FOO-001")
    assert field(c, "result") == "fail", c
    assert field(c, "failure_origin") == "test", c
    assert not committed_path(repo_root).exists()
    assert field(report, "overall") == "fail"


def test_plain_attribute_error_is_implementation_origin_and_kept(tmp_path):
    repo_root = (tmp_path / "plain").resolve()
    build_fixture(repo_root, "AttributeError(" + repr(ATTRIBUTE_ERROR_MESSAGE) + ")")
    assert committed_path(repo_root).is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    c = criterion(report, "AC-FOO-001")
    assert field(c, "result") == "fail", c
    assert field(c, "failure_origin") == "implementation", c
    assert committed_path(repo_root).is_file()