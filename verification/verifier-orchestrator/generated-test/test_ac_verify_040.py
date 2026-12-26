# hotdocs-criterion: sha256:d6274a758fc18b68d064e0c503f40eff829653898b989462ed1b7c80e4464a3d
import json
from pathlib import Path

import pytest

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def acceptance_text(criterion_id, covers):
    return (
        "# " + criterion_id + "\n"
        "\n"
        "Covers: " + covers + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a foo value\n"
        "When the foo thing happens\n"
        "Then the foo thing is done\n"
        "```\n"
    )


def requirement_text(req_id):
    return (
        "# " + req_id + "\n"
        "\n"
        "**" + req_id + "** — The foo thing MUST be done.\n"
    )


def build_fixture(base, raise_line):
    repo_root = base / "repo"
    repo_root.mkdir(parents=True)
    supplied_dir = base / "supplied"
    supplied_dir.mkdir(parents=True)
    supply_log = base / "supply.log"
    scorer_log = base / "scorer.log"

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Foo** — a foo thing.\n",
    )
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
        "Foo things get done.\n",
    )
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
        "Does foo things.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", "# Library\n\nNothing callable is documented.\n")
    write(comp / "requirements" / "R-FOO-001.md", requirement_text("R-FOO-001"))
    write(comp / "requirements" / "R-FOO-002.md", requirement_text("R-FOO-002"))
    write(comp / "acceptance" / "AC-FOO-001.md", acceptance_text("AC-FOO-001", "R-FOO-001"))
    write(comp / "acceptance" / "AC-FOO-002.md", acceptance_text("AC-FOO-002", "R-FOO-002"))

    # The component's own (empty) code.
    write(repo_root / "gen" / "foo" / "foo.py", "")

    # The sound, passing test file the stand-in supply hands out for AC-FOO-002.
    supplied_test = supplied_dir / "test_ac_foo_002.py"
    write(
        supplied_test,
        "def test_passes():\n"
        "    assert 1 + 1 == 2\n",
    )

    # Stand-in spec-bundle-assembler.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-' + criterion_id[-3:],\n"
        "        'criterion_text': 'Given a foo value',\n"
        "        'requirement_text': 'The foo thing MUST be done.',\n"
        "        'interface': '# Library',\n"
        "        'glossary': '# Glossary',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )

    # Stand-in test-supply.
    write(
        repo_root / "gen" / "test-supply" / "test_supply.py",
        "LOG = " + repr(str(supply_log)) + "\n"
        "TEST_PATH = " + repr(str(supplied_test)) + "\n"
        "\n"
        "\n"
        "class SuppliedStandIn:\n"
        "    def __init__(self, criterion_id, path):\n"
        "        self.criterion_id = criterion_id\n"
        "        self.path = path\n"
        "        self.authored = False\n"
        "        self.test_authoring = None\n"
        "        self.failure_origin = None\n"
        "        self.failure_message = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'criterion_id': self.criterion_id,\n"
        "            'path': self.path,\n"
        "            'authored': self.authored,\n"
        "            'test_authoring': self.test_authoring,\n"
        "            'failure_origin': self.failure_origin,\n"
        "            'failure_message': self.failure_message,\n"
        "        }\n"
        "\n"
        "\n"
        "def supply(component_id, criterion_id, repo_root, *, test_author=None, interpreter=None, assets=(), drivers=()):\n"
        "    with open(LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write('supply ' + criterion_id + '\\n')\n"
        "    if criterion_id == 'AC-FOO-001':\n"
        "        " + raise_line + "\n"
        "    return SuppliedStandIn(criterion_id, TEST_PATH)\n"
        "\n"
        "\n"
        "def discard(component_id, criterion_id, repo_root):\n"
        "    return None\n",
    )

    # Stand-in mutation-scorer.
    write(
        repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py",
        "import json\n"
        "\n"
        "LOG = " + repr(str(scorer_log)) + "\n"
        "\n"
        "\n"
        "class MutationResultStandIn:\n"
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
        "\n"
        "def score(component_id, repo_root, tests, environment):\n"
        "    with open(LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps([str(t) for t in tests]) + '\\n')\n"
        "    return MutationResultStandIn()\n",
    )

    return repo_root, supplied_test, supply_log, scorer_log


def criterion_by_id(report, criterion_id):
    matches = [c for c in field(report, "criteria") if field(c, "id") == criterion_id]
    assert len(matches) == 1, field(report, "criteria")
    return matches[0]


def test_exception_while_handling_criterion_fails_it_alone(tmp_path):
    raise_line = 'raise UnicodeEncodeError("utf-8", "\\ud800", 0, 1, "surrogates not allowed")'
    repo_root, supplied_test, supply_log, scorer_log = build_fixture(tmp_path, raise_line)

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    assert field(report, "component_id") == "comp-foo"
    assert field(report, "overall") == "fail"

    expected_exc = UnicodeEncodeError("utf-8", "\ud800", 0, 1, "surrogates not allowed")
    expected_message = (
        "specs/components/foo/acceptance/AC-FOO-001.md: UnicodeEncodeError: "
        + str(expected_exc)
    )

    first = criterion_by_id(report, "AC-FOO-001")
    assert field(first, "result") == "fail"
    assert field(first, "failure_origin") == "environment"
    detail = field(first, "failure_detail")
    assert field(detail, "message") == expected_message
    assert field(detail, "expected") is None
    assert field(detail, "actual") is None

    second = criterion_by_id(report, "AC-FOO-002")
    assert field(second, "result") == "pass"

    supply_lines = supply_log.read_text(encoding="utf-8").splitlines()
    assert "supply AC-FOO-001" in supply_lines
    assert "supply AC-FOO-002" in supply_lines

    assert scorer_log.is_file(), "mutation-scorer's score was never called"
    calls = [json.loads(line) for line in scorer_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(calls) >= 1
    for tests in calls:
        assert len(tests) == 1, tests
        assert Path(tests[0]).resolve() == supplied_test.resolve()


def test_keyboard_interrupt_propagates_out_of_verify(tmp_path):
    repo_root, supplied_test, supply_log, scorer_log = build_fixture(tmp_path, "raise KeyboardInterrupt()")

    with pytest.raises(KeyboardInterrupt):
        verifier_orchestrator.verify("comp-foo", repo_root)