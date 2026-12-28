# hotdocs-criterion: sha256:0450d53560a852e506ec0c94970f16a683c6dd7528d34cd5e7ca6556f302938a
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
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
        "Given a value of 1\n"
        "When bar is called with it\n"
        "Then it returns 1\n"
        "```\n"
    )


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': criterion_id.replace('AC-', 'R-', 1),\n"
        "        'criterion_text': 'Given a value of 1 When bar is called with it Then it returns 1',\n"
        "        'requirement_text': 'bar MUST return its argument.',\n"
        "        'interface': 'bar(x) -> int',\n"
        "        'glossary': 'Glossary.',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source():
    return (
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


def supply_source(mode, supplied_path):
    return (
        "from pathlib import Path\n"
        "\n"
        "MODE = " + repr(mode) + "\n"
        "SUPPLIED = " + repr(str(supplied_path)) + "\n"
        "\n"
        "class SuppliedTest:\n"
        "    def __init__(self, criterion_id, path):\n"
        "        self.criterion_id = criterion_id\n"
        "        self.path = path\n"
        "        self.authored = False\n"
        "        self.test_authoring = None\n"
        "        self.failure_origin = None\n"
        "        self.failure_message = None\n"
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
        "def supply(component_id, criterion_id, repo_root, *, test_author=None, interpreter=None, assets=(), drivers=()):\n"
        "    if criterion_id == 'AC-FOO-001':\n"
        "        if MODE == 'interrupt':\n"
        "            raise KeyboardInterrupt()\n"
        "        raise UnicodeEncodeError('utf-8', " + repr("\ud800") + ", 0, 1, 'surrogates not allowed')\n"
        "    return SuppliedTest(criterion_id, SUPPLIED)\n"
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
        "        self.faulty_output = {}\n"
        "        self.mutants = 0\n"
        "        self.killed = 0\n"
        "        self.survivors = []\n"
        "        self.shared_sites_skipped = 0\n"
        "        self.signal_sites_skipped = 0\n"
        "        self.containment = None\n"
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
        "def score(component_id, repo_root, tests, environment):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps([str(t) for t in tests]) + '\\n')\n"
        "    return MutationResult()\n"
    )


def build_fixture(tmp_path, mode):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    supplied = (tmp_path / "supplied" / "test_ac_foo_002.py")
    write(supplied, "def test_ok():\n    assert 1 + 1 == 2\n")
    supplied = supplied.resolve()
    log_path = (tmp_path / "score.log").resolve()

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
        "Returns its argument.\n",
    )
    write(
        repo_root / "specs" / "product" / "P-FOO.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "Foo capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — `bar` MUST return its argument.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** — `bar` MUST return an int for an int.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nbar(x) -> int\n```\n",
    )
    write(comp / "acceptance" / "AC-FOO-001.md", acceptance_text("AC-FOO-001", "R-FOO-001"))
    write(comp / "acceptance" / "AC-FOO-002.md", acceptance_text("AC-FOO-002", "R-FOO-002"))

    write(repo_root / "gen" / "foo" / "foo.py", "def bar(x):\n    return x\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(repo_root / "gen" / "test-supply" / "test_supply.py", supply_source(mode, supplied))
    write(
        repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py",
        scorer_source(log_path),
    )
    return repo_root, supplied, log_path


def criterion(report, criterion_id):
    for entry in field(report, "criteria"):
        if field(entry, "id") == criterion_id:
            return entry
    raise AssertionError("no criterion " + criterion_id + " in report")


def test_handling_exception_fails_only_that_criterion(tmp_path):
    repo_root, supplied, log_path = build_fixture(tmp_path, "unicode")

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
    assert calls, "mutation-scorer's score was never called"
    for tests in calls:
        assert [Path(t).resolve() for t in tests] == [supplied]


def test_keyboard_interrupt_propagates(tmp_path):
    repo_root, supplied, log_path = build_fixture(tmp_path, "interrupt")

    propagated = False
    try:
        verifier_orchestrator.verify("comp-foo", repo_root)
    except KeyboardInterrupt:
        propagated = True
    assert propagated, "KeyboardInterrupt did not propagate out of verify"