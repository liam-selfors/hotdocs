# hotdocs-criterion: sha256:9f035907406a4fd784d0fffab57d5627331d3153ebf8015c7f0f98f09304ed4a
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CRITERION_IDS = ["AC-QUX-001", "AC-QUX-002"]


def bundle_for(criterion_id):
    number = criterion_id.split("-")[-1]
    return {
        "component_id": "comp-qux",
        "criterion_id": criterion_id,
        "covers": "R-QUX-" + number,
        "criterion_text": "Given x is " + number + "\nWhen compute runs\nThen it returns x",
        "requirement_text": "R-QUX-" + number + " compute MUST return its argument.",
        "interface": "# Library\n\ncompute(x: int) -> int",
        "glossary": "# Glossary\n\nQux glossary.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def cached_test_source(criterion_id, passing):
    body = "    assert 1 + 1 == 2\n" if passing else "    assert 1 + 1 == 3\n"
    return (
        header_for(bundle_for(criterion_id))
        + "\n"
        + "\n"
        + "def test_cached():\n"
        + body
    )


def write_cached_test(repo_root, criterion_id, passing):
    name = "test_" + criterion_id.lower().replace("-", "_") + ".py"
    write(
        repo_root / "verification" / "qux" / "generated-test" / name,
        cached_test_source(criterion_id, passing),
    )


def build_fixture(tmp_path, second_passes=True):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    score_log = tmp_path / "score.log"

    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nQux glossary.\n")
    write(
        repo_root / "specs" / "product" / "qux-capability.md",
        "---\n"
        + "id: P-QUX\n"
        + "title: Qux capability\n"
        + "status: draft\n"
        + "owners: [qux-team]\n"
        + "---\n"
        + "\n"
        + "# Qux capability\n"
        + "\n"
        + "Qux computes values.\n",
    )

    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [qux-team]\n"
        + "depends_on: []\n"
        + "realizes: [P-QUX]\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "Qux computes values.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\ncompute(x: int) -> int\n```\n",
    )
    for criterion_id in CRITERION_IDS:
        number = criterion_id.split("-")[-1]
        rid = "R-QUX-" + number
        write(
            comp / "requirements" / (rid + ".md"),
            "# " + rid + "\n\n**" + rid + "** — `compute` MUST return its argument.\n",
        )
        write(
            comp / "acceptance" / (criterion_id + ".md"),
            "# " + criterion_id + "\n"
            + "\n"
            + "Covers: " + rid + "\n"
            + "Kind: generated-test\n"
            + "\n"
            + "```gherkin\n"
            + "Given x is " + number + "\n"
            + "When compute runs\n"
            + "Then it returns x\n"
            + "```\n",
        )

    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def compute(x: int) -> int:\n    return x\n",
    )

    bundles = {cid: bundle_for(cid) for cid in CRITERION_IDS}
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLES = " + repr(bundles) + "\n"
        + "\n"
        + "\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    return dict(BUNDLES[criterion_id])\n",
    )

    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class ProbeReport:\n"
        + "    def __init__(self):\n"
        + "        self.ok = True\n"
        + "        self.findings = []\n"
        + "\n"
        + "    def to_dict(self):\n"
        + "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        + "\n"
        + "\n"
        + "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        + "    return ProbeReport()\n",
    )

    write(
        repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py",
        "LOG = " + repr(str(score_log)) + "\n"
        + "\n"
        + "\n"
        + "class MutationResult:\n"
        + "    def __init__(self):\n"
        + "        self.mutation_score = 0.1\n"
        + "        self.mutation_error = None\n"
        + "        self.faulty_tests = []\n"
        + "        self.faulty_output = {}\n"
        + "        self.mutants = 10\n"
        + "        self.killed = 1\n"
        + "        self.survivors = ['qux.py:2: mutant ' + str(i) for i in range(9)]\n"
        + "        self.shared_sites_skipped = 0\n"
        + "        self.signal_sites_skipped = 0\n"
        + "        self.containment = 'contained by the caller'\n"
        + "\n"
        + "    def to_dict(self):\n"
        + "        return {\n"
        + "            'mutation_score': self.mutation_score,\n"
        + "            'mutation_error': self.mutation_error,\n"
        + "            'faulty_tests': list(self.faulty_tests),\n"
        + "            'faulty_output': dict(self.faulty_output),\n"
        + "            'mutants': self.mutants,\n"
        + "            'killed': self.killed,\n"
        + "            'survivors': list(self.survivors),\n"
        + "            'shared_sites_skipped': self.shared_sites_skipped,\n"
        + "            'signal_sites_skipped': self.signal_sites_skipped,\n"
        + "            'containment': self.containment,\n"
        + "        }\n"
        + "\n"
        + "\n"
        + "def score(component_id, repo_root, tests, environment):\n"
        + "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        + "        fh.write('score ' + str(component_id) + '\\n')\n"
        + "    return MutationResult()\n",
    )

    write_cached_test(repo_root, "AC-QUX-001", True)
    write_cached_test(repo_root, "AC-QUX-002", second_passes)
    return repo_root, score_log


def criterion_result(report, criterion_id):
    for c in field(report, "criteria"):
        if field(c, "id") == criterion_id:
            return field(c, "result")
    raise AssertionError("criterion " + criterion_id + " missing from report")


def test_mutate_false_both_pass(tmp_path):
    repo_root, score_log = build_fixture(tmp_path, second_passes=True)

    report = verifier_orchestrator.verify("comp-qux", repo_root, mutate=False)

    assert field(report, "overall") == "pass"
    assert field(report, "mutation_score") is None
    assert field(report, "mutation_error") is None
    assert field(report, "mutation_mutants") is None
    assert field(report, "mutation_killed") is None
    assert field(report, "mutation_threshold") is None
    assert list(field(report, "mutation_survivors")) == []
    assert criterion_result(report, "AC-QUX-001") == "pass"
    assert criterion_result(report, "AC-QUX-002") == "pass"
    assert not score_log.exists()


def test_mutate_false_second_fails(tmp_path):
    repo_root, score_log = build_fixture(tmp_path, second_passes=False)

    report = verifier_orchestrator.verify("comp-qux", repo_root, mutate=False)

    assert field(report, "overall") == "fail"
    assert criterion_result(report, "AC-QUX-002") == "fail"
    assert not score_log.exists()


def test_mutate_default_scores(tmp_path):
    repo_root, score_log = build_fixture(tmp_path, second_passes=True)

    report = verifier_orchestrator.verify("comp-qux", repo_root)

    assert field(report, "overall") == "fail"
    assert field(report, "mutation_score") == 0.1
    assert score_log.exists()
    lines = [line for line in score_log.read_text(encoding="utf-8").splitlines() if line]
    assert len(lines) == 1