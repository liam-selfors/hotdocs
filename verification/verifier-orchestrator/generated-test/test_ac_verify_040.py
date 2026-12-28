# hotdocs-criterion: sha256:b1fa6a397aebb58e440367fddd2d9fb821750faeba0e11bf12d52bc28481067e
import json
from pathlib import Path

import pytest

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


SUPPLY_BODY = r'''

class Supplied:
    def __init__(self, criterion_id, path):
        self.criterion_id = criterion_id
        self.path = path
        self.authored = False
        self.test_authoring = None
        self.failure_origin = None
        self.failure_message = None

    def to_dict(self):
        return {
            "criterion_id": self.criterion_id,
            "path": self.path,
            "authored": self.authored,
            "test_authoring": self.test_authoring,
            "failure_origin": self.failure_origin,
            "failure_message": self.failure_message,
        }


def supply(component_id, criterion_id, repo_root, *, test_author=None, interpreter=None, assets=(), drivers=()):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("supply " + criterion_id + "\n")
    if criterion_id == "AC-FOO-001":
        if MODE == "interrupt":
            raise KeyboardInterrupt()
        raise UnicodeEncodeError("utf-8", "\ud800", 0, 1, "surrogates not allowed")
    d = Path(SUPPLIED_DIR)
    d.mkdir(parents=True, exist_ok=True)
    p = d / "test_ac_foo_002.py"
    p.write_text("def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    return Supplied(criterion_id, str(p))


def discard(component_id, criterion_id, repo_root):
    return None
'''

SCORER_BODY = r'''

class Result:
    def __init__(self):
        self.mutation_score = 1.0
        self.mutation_error = None
        self.faulty_tests = []
        self.faulty_output = {}
        self.mutants = 0
        self.killed = 0
        self.survivors = []
        self.shared_sites_skipped = 0
        self.signal_sites_skipped = 0
        self.containment = None

    def to_dict(self):
        return {
            "mutation_score": self.mutation_score,
            "mutation_error": self.mutation_error,
            "faulty_tests": list(self.faulty_tests),
            "faulty_output": dict(self.faulty_output),
            "mutants": self.mutants,
            "killed": self.killed,
            "survivors": list(self.survivors),
            "shared_sites_skipped": self.shared_sites_skipped,
            "signal_sites_skipped": self.signal_sites_skipped,
            "containment": self.containment,
        }


def score(component_id, repo_root, tests, environment):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps([str(t) for t in tests]) + "\n")
    return Result()
'''

ASSEMBLER_BODY = r'''

def assemble_criterion(component_id, criterion_id, repo_root):
    n = criterion_id.split("-")[-1]
    return {
        "component_id": component_id,
        "criterion_id": criterion_id,
        "covers": "R-FOO-" + n,
        "criterion_text": "Given a thing When it runs Then it works",
        "requirement_text": "The thing MUST work.",
        "interface": "",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
'''

PROBE_BODY = r'''

class Report:
    def __init__(self):
        self.ok = True
        self.findings = []

    def to_dict(self):
        return {"ok": self.ok, "findings": list(self.findings)}


def probe(test_source, criterion_bundle, module_name, **kwargs):
    return Report()
'''


def build_fixture(base, mode):
    repo = base / "repo"
    supplied_dir = base / "supplied"
    supply_log = base / "supply.log"
    score_log = base / "score.log"

    comp = repo / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n\n"
        "# Foo\n\n## Purpose\n\nA fixture component.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", "# Library\n\nThe module exports nothing.\n")
    for n in ("001", "002"):
        write(
            comp / "requirements" / ("R-FOO-" + n + ".md"),
            "# R-FOO-" + n + "\n\n**R-FOO-" + n + "** — The thing MUST work.\n",
        )
        write(
            comp / "acceptance" / ("AC-FOO-" + n + ".md"),
            "# AC-FOO-" + n + "\n\n"
            "Covers: R-FOO-" + n + "\n"
            "Kind: generated-test\n\n"
            "```gherkin\n"
            "Given a thing\n"
            "When it runs\n"
            "Then it works\n"
            "```\n",
        )
    write(
        repo / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n\n"
        "# P-FOO\n\nA fixture capability.\n",
    )
    write(repo / "specs" / "glossary.md", "# Glossary\n\nNothing.\n")
    write(repo / "gen" / "foo" / "foo.py", "")

    write(
        repo / "gen" / "test-supply" / "test_supply.py",
        "from pathlib import Path\n\n"
        "LOG = " + repr(str(supply_log)) + "\n"
        "SUPPLIED_DIR = " + repr(str(supplied_dir)) + "\n"
        "MODE = " + repr(mode) + "\n"
        + SUPPLY_BODY,
    )
    write(
        repo / "gen" / "mutation-scorer" / "mutation_scorer.py",
        "import json\n\n"
        "LOG = " + repr(str(score_log)) + "\n"
        + SCORER_BODY,
    )
    write(
        repo / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_BODY,
    )
    write(repo / "gen" / "test-probe" / "test_probe.py", PROBE_BODY)

    return repo, supplied_dir / "test_ac_foo_002.py", score_log


def test_exception_in_supply_fails_only_that_criterion(tmp_path):
    repo, supplied_path, score_log = build_fixture(tmp_path, "unicode")

    report = verifier_orchestrator.verify("comp-foo", repo)

    assert field(report, "component_id") == "comp-foo"
    assert field(report, "overall") == "fail"

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    assert "AC-FOO-001" in criteria
    assert "AC-FOO-002" in criteria

    c1 = criteria["AC-FOO-001"]
    assert field(c1, "result") == "fail"
    assert field(c1, "failure_origin") == "environment"
    exc = UnicodeEncodeError("utf-8", "\ud800", 0, 1, "surrogates not allowed")
    expected_message = (
        "specs/components/foo/acceptance/AC-FOO-001.md: UnicodeEncodeError: " + str(exc)
    )
    detail = field(c1, "failure_detail")
    assert field(detail, "message") == expected_message
    assert field(detail, "expected") is None
    assert field(detail, "actual") is None

    c2 = criteria["AC-FOO-002"]
    assert field(c2, "result") == "pass"

    assert score_log.is_file(), "mutation-scorer's score was never called"
    calls = [json.loads(line) for line in score_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert calls, "mutation-scorer's score was never called"
    want = supplied_path.resolve()
    for tests in calls:
        assert len(tests) == 1, tests
        assert Path(tests[0]).resolve() == want


def test_keyboard_interrupt_in_supply_propagates(tmp_path):
    repo, _supplied_path, _score_log = build_fixture(tmp_path, "interrupt")

    with pytest.raises(KeyboardInterrupt):
        verifier_orchestrator.verify("comp-foo", repo)