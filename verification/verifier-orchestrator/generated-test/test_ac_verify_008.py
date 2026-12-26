# hotdocs-criterion: sha256:999d92e8cb93f5b93f31bef4a55b710fa633a148f2bb1bdc002dd74a60bf87f8
import hashlib
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    covers = 'R-' + criterion_id[3:]\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': covers,\n"
        "        'criterion_text': " + repr("Given a thing\nWhen it runs\nThen it works") + ",\n"
        "        'requirement_text': " + repr("The thing MUST work.") + ",\n"
        "        'interface': " + repr("# Library\n\nNo callables.") + ",\n"
        "        'glossary': '',\n"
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
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n"
    )


GENERATED_TEST_CONTENT = (
    "def test_arithmetic_holds():\n"
    "    assert 1 + 1 == 2\n"
)


def build_fixture(repo_root):
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux does things.\n",
    )
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — The test of qux MUST pass.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** — Qux MUST be clearly documented.\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\nNo callables.\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the qux module\n"
        "When its test runs\n"
        "Then the test passes\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-002.md",
        "# AC-QUX-002\n"
        "\n"
        "Covers: R-QUX-002\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the qux documentation\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def snapshot(repo_root):
    result = {}
    for top in (
        repo_root / "gen" / "qux",
        repo_root / "specs" / "components" / "qux" / "acceptance",
    ):
        for p in sorted(top.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                result[str(p.relative_to(repo_root))] = hashlib.sha256(
                    p.read_bytes()
                ).hexdigest()
    return result


def report_dict(report):
    if isinstance(report, dict):
        return report
    return report.to_dict()


def test_verify_twice_gives_identical_reports(tmp_path):
    repo_root = tmp_path.resolve()
    build_fixture(repo_root)

    judge_log = repo_root / "judge.log"
    author_log = repo_root / "author.log"

    def judge(bundle):
        with open(judge_log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {"result": "pass", "rationale": "The documentation is clear."}

    def test_author(bundle):
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": GENERATED_TEST_CONTENT,
            },
        }

    before = snapshot(repo_root)

    first = verifier_orchestrator.verify(
        "comp-qux", repo_root, judge=judge, test_author=test_author
    )
    between = snapshot(repo_root)
    assert between == before

    second = verifier_orchestrator.verify(
        "comp-qux", repo_root, judge=judge, test_author=test_author
    )
    after = snapshot(repo_root)
    assert after == before

    assert judge_log.is_file()
    assert len(judge_log.read_text(encoding="utf-8").splitlines()) >= 2

    first_dict = report_dict(first)
    second_dict = report_dict(second)

    criteria = field(first, "criteria")
    ids = sorted(field(c, "id") for c in criteria)
    assert ids == ["AC-QUX-001", "AC-QUX-002"]

    assert first_dict == second_dict
    assert field(first, "overall") == field(second, "overall")
    assert field(first, "criteria") == field(second, "criteria")
    assert field(first, "requirement_results") == field(second, "requirement_results")
    assert field(first, "mutation_score") == field(second, "mutation_score")
    assert field(first, "interface_drift") == field(second, "interface_drift")
    assert field(first, "containment") == field(second, "containment")