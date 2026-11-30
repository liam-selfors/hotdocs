# hotdocs-criterion: sha256:b610650b12c40f60e03949fb2b2aa071008bbbc16574744c30eabe665bc84671
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXT = {
    "criterion_text": "Given foo\nWhen run is called\nThen it returns 1",
    "requirement_text": "# R-FOO-001\n\n**R-FOO-001** - run() MUST return 1.",
    "interface": "# Library\n\n```\nrun()\n```",
    "glossary": "# Glossary",
    "testing": "",
}


def header_line():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "BUNDLE_TEXT = " + repr(BUNDLE_TEXT) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': BUNDLE_TEXT['criterion_text'],\n"
        "        'requirement_text': BUNDLE_TEXT['requirement_text'],\n"
        "        'interface': BUNDLE_TEXT['interface'],\n"
        "        'glossary': BUNDLE_TEXT['glossary'],\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': BUNDLE_TEXT['testing'],\n"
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


def build_fixture(root, raise_line):
    comp = root / "specs" / "components" / "foo"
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
        "Returns one.\n",
    )
    write(
        root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "Foo returns one.\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\n```\nrun()\n```\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** - run() MUST return 1.\n",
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
        "When run is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(root / "gen" / "test-probe" / "test_probe.py", probe_source())

    committed = root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
    write(
        committed,
        header_line() + "\n"
        "class DriverMisuse(AttributeError):\n"
        "    pass\n"
        "\n"
        "\n"
        "def test_drag():\n"
        "    " + raise_line + "\n",
    )
    return committed


def criterion(report, cid):
    for c in field(report, "criteria"):
        if field(c, "id") == cid:
            return c
    raise AssertionError("criterion " + cid + " not in report")


def test_driver_misuse_is_test_origin_and_discards(tmp_path):
    root = tmp_path.resolve()
    committed = build_fixture(
        root,
        "raise DriverMisuse("
        + repr("browser driver: Element has no drag; see specs/architecture/test-driver-browser.md")
        + ")",
    )
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", root)

    c = criterion(report, "AC-FOO-001")
    assert field(c, "result") == "fail"
    assert field(c, "failure_origin") == "test"
    assert not committed.exists()
    assert field(report, "overall") == "fail"


def test_plain_attribute_error_is_implementation_origin_and_kept(tmp_path):
    root = tmp_path.resolve()
    committed = build_fixture(
        root,
        "raise AttributeError(" + repr("'Element' object has no attribute 'drag'") + ")",
    )
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", root)

    c = criterion(report, "AC-FOO-001")
    assert field(c, "result") == "fail"
    assert field(c, "failure_origin") == "implementation"
    assert committed.is_file()