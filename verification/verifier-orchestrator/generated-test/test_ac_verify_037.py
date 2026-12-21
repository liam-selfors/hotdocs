# hotdocs-criterion: sha256:26d41d1527f5be1d1f29e505671e1438e82fb81ce51f93cc69583122300d5b79
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXT = {
    "criterion_text": "Given foo\nWhen run is called\nThen it returns 1",
    "requirement_text": "R-FOO-001: run() MUST return 1.",
    "interface": "# Library\n\nrun()",
    "glossary": "# Glossary",
    "testing": "",
}

DRIVER_MISUSE_RAISE = (
    '    raise DriverMisuse("browser driver: Element has no drag; '
    'see specs/architecture/test-driver-browser.md")\n'
)

PLAIN_ATTRIBUTE_RAISE = (
    "    raise AttributeError(\"'Element' object has no attribute 'drag'\")\n"
)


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
    bundle = {
        "component_id": "comp-foo",
        "criterion_id": "AC-FOO-001",
        "covers": "R-FOO-001",
        "criterion_text": BUNDLE_TEXT["criterion_text"],
        "requirement_text": BUNDLE_TEXT["requirement_text"],
        "interface": BUNDLE_TEXT["interface"],
        "glossary": BUNDLE_TEXT["glossary"],
        "dependency_interfaces": {},
        "testing": BUNDLE_TEXT["testing"],
    }
    return (
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    b = dict(BUNDLE)\n"
        "    b['component_id'] = component_id\n"
        "    b['criterion_id'] = criterion_id\n"
        "    return b\n"
    )


def probe_source():
    return (
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n"
    )


def scorer_source():
    return (
        "class MutationResult:\n"
        "    def __init__(self):\n"
        "        self.mutation_score = 1.0\n"
        "        self.mutation_error = None\n"
        "        self.faulty_tests = []\n"
        "        self.mutants = 0\n"
        "        self.killed = 0\n"
        "        self.survivors = []\n"
        "        self.shared_sites_skipped = 0\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'mutation_score': self.mutation_score,\n"
        "            'mutation_error': self.mutation_error,\n"
        "            'faulty_tests': list(self.faulty_tests),\n"
        "            'mutants': self.mutants,\n"
        "            'killed': self.killed,\n"
        "            'survivors': list(self.survivors),\n"
        "            'shared_sites_skipped': self.shared_sites_skipped,\n"
        "        }\n"
        "\n"
        "\n"
        "def score(component_id, repo_root, tests, environment):\n"
        "    return MutationResult()\n"
    )


def build_fixture(repo_root, raise_line):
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
        "# R-FOO-001\n\n**R-FOO-001** — `run()` MUST return 1.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nrun()\n```\n\nReturns 1.\n",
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
        "Returns one.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py", scorer_source())

    committed = repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
    write(
        committed,
        header_line() + "\n"
        "import foo\n"
        "\n"
        "\n"
        "class DriverMisuse(AttributeError):\n"
        "    pass\n"
        "\n"
        "\n"
        "def test_drag():\n"
        "    assert foo.run() == 1\n"
        + raise_line,
    )
    return committed


def find_criterion(report, criterion_id):
    for c in field(report, "criteria"):
        if field(c, "id") == criterion_id:
            return c
    raise AssertionError("criterion " + criterion_id + " not in report")


def test_driver_misuse_is_a_test_failure_and_discards_the_committed_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = build_fixture(repo_root, DRIVER_MISUSE_RAISE)
    assert committed.exists()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    c = find_criterion(report, "AC-FOO-001")
    assert field(c, "result") == "fail"
    assert field(c, "failure_origin") == "test"
    assert not committed.exists()
    assert field(report, "overall") == "fail"


def test_plain_attribute_error_is_an_implementation_failure_and_keeps_the_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = build_fixture(repo_root, PLAIN_ATTRIBUTE_RAISE)
    assert committed.exists()

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    c = find_criterion(report, "AC-FOO-001")
    assert field(c, "result") == "fail"
    assert field(c, "failure_origin") == "implementation"
    assert committed.exists()