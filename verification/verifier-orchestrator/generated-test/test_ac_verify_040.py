# hotdocs-criterion: sha256:64a6fe8827d82768fc7269d8f32d69395dced8a720de73451ebed6d02fcc82a2
import json
from pathlib import Path

import pytest

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-' + criterion_id[3:],\n"
    "        'criterion_text': 'Given a value When bar is called Then it returns 1',\n"
    "        'requirement_text': 'bar MUST return 1.',\n"
    "        'interface': 'bar() -> int',\n"
    "        'glossary': 'Glossary.',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
)

PROBE_SOURCE = (
    "class ProbeReport:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "    def to_dict(self):\n"
    "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return ProbeReport()\n"
)

PASSING_TEST_SOURCE = (
    "def test_passes():\n"
    "    assert 1 + 1 == 2\n"
)


def supply_source(passing_path, first_raises):
    return (
        "class SuppliedTest:\n"
        "    def __init__(self, criterion_id, path):\n"
        "        self.criterion_id = criterion_id\n"
        "        self.path = path\n"
        "        self.authored = False\n"
        "        self.test_authoring = None\n"
        "        self.failure_origin = None\n"
        "        self.failure_message = None\n"
        "    def to_dict(self):\n"
        "        return {'criterion_id': self.criterion_id, 'path': self.path,\n"
        "                'authored': self.authored, 'test_authoring': self.test_authoring,\n"
        "                'failure_origin': self.failure_origin,\n"
        "                'failure_message': self.failure_message}\n"
        "\n"
        "PASSING_PATH = " + repr(str(passing_path)) + "\n"
        "\n"
        "def supply(component_id, criterion_id, repo_root, *, test_author=None,\n"
        "           interpreter=None, assets=(), drivers=()):\n"
        "    if criterion_id == 'AC-FOO-001':\n"
        "        " + first_raises + "\n"
        "    return SuppliedTest(criterion_id, PASSING_PATH)\n"
        "\n"
        "def discard(component_id, criterion_id, repo_root):\n"
        "    return None\n"
    )


def scorer_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "class MutationResult:\n"
        "    def __init__(self):\n"
        "        self.mutation_score = 1.0\n"
        "        self.mutation_error = None\n"
        "        self.faulty_tests = []\n"
        "        self.mutants = 0\n"
        "        self.killed = 0\n"
        "        self.survivors = []\n"
        "        self.shared_sites_skipped = 0\n"
        "    def to_dict(self):\n"
        "        return {'mutation_score': self.mutation_score,\n"
        "                'mutation_error': self.mutation_error,\n"
        "                'faulty_tests': list(self.faulty_tests),\n"
        "                'mutants': self.mutants, 'killed': self.killed,\n"
        "                'survivors': list(self.survivors),\n"
        "                'shared_sites_skipped': self.shared_sites_skipped}\n"
        "\n"
        "def score(component_id, repo_root, tests, environment):\n"
        "    with open(LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps([str(t) for t in tests]) + '\\n')\n"
        "    return MutationResult()\n"
    )


def acceptance_text(n):
    return (
        "# AC-FOO-00" + n + "\n"
        "\n"
        "Covers: R-FOO-00" + n + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a value of one\n"
        "When bar is called\n"
        "Then it returns 1\n"
        "```\n"
    )


def build_fixture(base, first_raises):
    repo_root = base / "repo"
    supplied_dir = base / "supplied"
    passing_path = supplied_dir / "test_ac_foo_002.py"
    log_path = base / "score.log"
    write(passing_path, PASSING_TEST_SOURCE)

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
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nbar() -> int\n```\n",
    )
    for n in ("1", "2"):
        write(
            comp / "requirements" / ("R-FOO-00" + n + ".md"),
            "# R-FOO-00" + n + "\n\n**R-FOO-00" + n + "** — `bar` MUST return 1.\n",
        )
        write(comp / "acceptance" / ("AC-FOO-00" + n + ".md"), acceptance_text(n))
    write(
        repo_root / "specs" / "product" / "P-FOO.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Foo capability\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNone.\n")

    write(repo_root / "gen" / "foo" / "foo.py", "def bar():\n    return 1\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    write(
        repo_root / "gen" / "test-supply" / "test_supply.py",
        supply_source(passing_path, first_raises),
    )
    write(
        repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py",
        scorer_source(log_path),
    )
    return repo_root, passing_path, log_path


def by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def test_exception_in_supply_fails_only_that_criterion(tmp_path):
    raise_stmt = (
        "raise UnicodeEncodeError("
        + repr("utf-8") + ", " + repr("\ud800") + ", 0, 1, "
        + repr("surrogates not allowed") + ")"
    )
    repo_root, passing_path, log_path = build_fixture(tmp_path, raise_stmt)

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    assert field(report, "component_id") == "comp-foo"
    assert field(report, "overall") == "fail"

    criteria = by_id(report)
    first = criteria["AC-FOO-001"]
    assert field(first, "result") == "fail"
    assert field(first, "failure_origin") == "environment"
    exc_text = str(
        UnicodeEncodeError("utf-8", "\ud800", 0, 1, "surrogates not allowed")
    )
    detail = field(first, "failure_detail")
    assert field(detail, "message") == (
        "specs/components/foo/acceptance/AC-FOO-001.md: UnicodeEncodeError: "
        + exc_text
    )
    assert field(detail, "expected") is None
    assert field(detail, "actual") is None

    second = criteria["AC-FOO-002"]
    assert field(second, "result") == "pass"

    assert log_path.is_file(), "mutation-scorer's score was never called"
    calls = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert calls, "mutation-scorer's score was never called"
    expected = [str(passing_path.resolve())]
    for tests in calls:
        assert [str(Path(t).resolve()) for t in tests] == expected


def test_keyboard_interrupt_in_supply_propagates(tmp_path):
    repo_root, _, _ = build_fixture(tmp_path, "raise KeyboardInterrupt()")

    with pytest.raises(KeyboardInterrupt):
        verifier_orchestrator.verify("comp-foo", repo_root)