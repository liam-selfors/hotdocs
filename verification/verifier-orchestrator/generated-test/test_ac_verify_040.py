# hotdocs-criterion: sha256:11c9cc93edd2310daa720425353c91cbb2ad7dbae10f37ca7da96f6b002d23f6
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
        "Given a value of one\n"
        "When the value is read\n"
        "Then it is one\n"
        "```\n"
    )


def supply_source(raise_line, passing_path):
    return (
        "class _Supplied:\n"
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
        "def supply(component_id, criterion_id, repo_root, *, test_author=None,"
        " interpreter=None, assets=(), drivers=()):\n"
        "    if criterion_id == " + repr("AC-FOO-001") + ":\n"
        "        " + raise_line + "\n"
        "    return _Supplied(criterion_id, " + repr(passing_path) + ")\n"
        "\n"
        "\n"
        "def discard(component_id, criterion_id, repo_root):\n"
        "    return None\n"
    )


def scorer_source(log_path):
    return (
        "import json\n"
        "\n"
        "\n"
        "class _Result:\n"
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
        "    with open(" + repr(log_path) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps([str(t) for t in tests]) + '\\n')\n"
        "    return _Result()\n"
    )


def build_fixture(repo_root, raise_line):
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
        "Holds a value.\n",
    )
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
        "Holds a value.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Value** — a number.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — The value MUST be one.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** — The value MUST be readable.\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\nThe module holds a value.\n")
    write(comp / "acceptance" / "AC-FOO-001.md", acceptance_text("AC-FOO-001", "R-FOO-001"))
    write(comp / "acceptance" / "AC-FOO-002.md", acceptance_text("AC-FOO-002", "R-FOO-002"))

    write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")

    passing = repo_root / "supplied" / "test_ac_foo_002.py"
    write(passing, "def test_value_is_one():\n    assert 1 == 1\n")

    write(
        repo_root / "gen" / "test-supply" / "test_supply.py",
        supply_source(raise_line, str(passing.resolve())),
    )

    log_path = repo_root / "scorer.log"
    write(
        repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py",
        scorer_source(str(log_path)),
    )
    return passing, log_path


def criterion(report, criterion_id):
    matches = [c for c in field(report, "criteria") if field(c, "id") == criterion_id]
    assert len(matches) == 1, field(report, "criteria")
    return matches[0]


def test_exception_in_supply_fails_only_that_criterion(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    raise_line = (
        "raise UnicodeEncodeError("
        + repr("utf-8") + ", " + repr("\ud800") + ", 0, 1, "
        + repr("surrogates not allowed") + ")"
    )
    passing, log_path = build_fixture(repo_root, raise_line)

    report = verifier_orchestrator.verify("comp-foo", repo_root)

    assert field(report, "component_id") == "comp-foo"
    assert field(report, "overall") == "fail"

    exc = UnicodeEncodeError("utf-8", "\ud800", 0, 1, "surrogates not allowed")
    first = criterion(report, "AC-FOO-001")
    assert field(first, "result") == "fail"
    assert field(first, "failure_origin") == "environment"
    detail = field(first, "failure_detail")
    assert field(detail, "message") == (
        "specs/components/foo/acceptance/AC-FOO-001.md: UnicodeEncodeError: " + str(exc)
    )
    assert field(detail, "expected") is None
    assert field(detail, "actual") is None

    second = criterion(report, "AC-FOO-002")
    assert field(second, "result") == "pass"

    assert log_path.is_file(), "mutation-scorer's score was never called"
    calls = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert calls
    expected = [str(passing.resolve())]
    for tests in calls:
        assert [str(Path(t).resolve()) for t in tests] == expected


def test_keyboard_interrupt_in_supply_propagates(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "raise KeyboardInterrupt()")

    with pytest.raises(KeyboardInterrupt):
        verifier_orchestrator.verify("comp-foo", repo_root)