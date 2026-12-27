# hotdocs-criterion: sha256:3f2ec0fe9bf612990edcbdca55642ce09051a102617193fcbd5eb21f5536714b
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


DRIVER_MISUSE_BODY = (
    "class DriverMisuse(AttributeError):\n"
    "    pass\n"
    "\n"
    "\n"
    "def test_drag():\n"
    "    raise DriverMisuse("
    + repr("browser driver: Element has no drag; see specs/architecture/test-driver-browser.md")
    + ")\n"
)

PLAIN_ATTRIBUTE_ERROR_BODY = (
    "def test_drag():\n"
    "    raise AttributeError("
    + repr("'Element' object has no attribute 'drag'")
    + ")\n"
)

CRITERION_TEXT = (
    "# AC-FOO-001\n"
    "\n"
    "Covers: R-FOO-001\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given the foo module\n"
    "When run() is called\n"
    "Then it returns 1\n"
    "```\n"
)

REQUIREMENT_TEXT = (
    "# R-FOO-001\n"
    "\n"
    "**R-FOO-001** - `run()` MUST return 1.\n"
)

INTERFACE_TEXT = (
    "# Library\n"
    "\n"
    "```\n"
    "run() -> int\n"
    "```\n"
)


def bundle_dict():
    return {
        "component_id": "comp-foo",
        "criterion_id": "AC-FOO-001",
        "covers": "R-FOO-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_line(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, test_body):
    repo_root = Path(repo_root)
    comp = repo_root / "specs" / "components" / "foo"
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
        "Foo returns one.\n",
    )
    write(comp / "requirements" / "R-FOO-001.md", REQUIREMENT_TEXT)
    write(comp / "acceptance" / "AC-FOO-001.md", CRITERION_TEXT)
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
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
        "Foo returns one.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")

    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")

    bundle = bundle_dict()
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "BUNDLE = " + repr(bundle) + "\n"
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
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n",
    )

    write(
        repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py",
        "class MutationResult:\n"
        "    def __init__(self):\n"
        "        self.mutation_score = 1.0\n"
        "        self.mutation_error = None\n"
        "        self.faulty_tests = []\n"
        "        self.faulty_output = {}\n"
        "        self.mutants = 0\n"
        "        self.killed = 0\n"
        "        self.survivors = []\n"
        "        self.shared_sites_skipped = 0\n"
        "        self.signal_sites_skipped = 0\n"
        "        self.containment = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'mutation_score': self.mutation_score,\n"
        "            'mutation_error': self.mutation_error,\n"
        "            'faulty_tests': list(self.faulty_tests),\n"
        "            'faulty_output': dict(self.faulty_output),\n"
        "            'mutants': self.mutants,\n"
        "            'killed': self.killed,\n"
        "            'survivors': list(self.survivors),\n"
        "            'shared_sites_skipped': self.shared_sites_skipped,\n"
        "            'signal_sites_skipped': self.signal_sites_skipped,\n"
        "            'containment': self.containment,\n"
        "        }\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return self.to_dict()[key]\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return self.to_dict().get(key, default)\n"
        "\n"
        "\n"
        "def score(component_id, repo_root, tests, environment):\n"
        "    return MutationResult()\n",
    )

    committed = repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
    write(committed, header_line(bundle) + "\n" + test_body)
    return committed


def criterion(report, criterion_id):
    entries = [c for c in field(report, "criteria") if field(c, "id") == criterion_id]
    assert len(entries) == 1, field(report, "criteria")
    return entries[0]


def origin_of(entry):
    return entry["failure_origin"] if isinstance(entry, dict) else getattr(entry, "failure_origin")


def test_driver_misuse_is_a_test_failure_and_discards_committed_test(tmp_path):
    repo_root = tmp_path / "repo"
    committed = build_fixture(repo_root, DRIVER_MISUSE_BODY)
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root, test_author=None)

    entry = criterion(report, "AC-FOO-001")
    assert field(entry, "result") == "fail", entry
    assert origin_of(entry) == "test", entry
    assert not committed.exists()
    assert field(report, "overall") == "fail"


def test_plain_attribute_error_is_an_implementation_failure_and_keeps_test(tmp_path):
    repo_root = tmp_path / "repo"
    committed = build_fixture(repo_root, PLAIN_ATTRIBUTE_ERROR_BODY)
    assert committed.is_file()

    report = verifier_orchestrator.verify("comp-foo", repo_root, test_author=None)

    entry = criterion(report, "AC-FOO-001")
    assert field(entry, "result") == "fail", entry
    assert origin_of(entry) == "implementation", entry
    assert committed.is_file()