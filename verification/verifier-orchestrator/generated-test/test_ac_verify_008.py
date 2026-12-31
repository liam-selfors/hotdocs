# hotdocs-criterion: sha256:325801f37c3303d7309abb13fbece6ed3e616b06a3a571a7a99fc5a02324cb4f
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_dict(report):
    if isinstance(report, dict):
        return report
    return report.to_dict()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


INTERFACE_TEXT = "\n".join([
    "# Library",
    "",
    "```",
    "bar(x)",
    "```",
    "",
    "`bar` returns its argument unchanged.",
    "",
])

REQ_001 = "\n".join([
    "# R-QUX-001",
    "",
    "**R-QUX-001** — `bar(x)` MUST return `x` unchanged.",
    "",
])

REQ_002 = "\n".join([
    "# R-QUX-002",
    "",
    "**R-QUX-002** — The interface text MUST be clear.",
    "",
])

AC_001 = "\n".join([
    "# AC-QUX-001",
    "",
    "Covers: R-QUX-001",
    "Kind: generated-test",
    "",
    "```gherkin",
    "Given the number 2",
    "When bar is called with it",
    "Then the result is 2",
    "```",
    "",
])

AC_002 = "\n".join([
    "# AC-QUX-002",
    "",
    "Covers: R-QUX-002",
    "Kind: llm-judge",
    "",
    "```gherkin",
    "Given the interface text",
    "When a reader reads it",
    "Then it is clear",
    "```",
    "",
])

CRITERIA = {
    "AC-QUX-001": ("R-QUX-001", AC_001, REQ_001),
    "AC-QUX-002": ("R-QUX-002", AC_002, REQ_002),
}

GENERATED_TEST_SOURCE = "\n".join([
    "import qux",
    "",
    "",
    "def test_bar_returns_argument():",
    "    assert qux.bar(2) == 2",
    "    assert qux.bar(7) == 7",
    "",
])


def assembler_source():
    lines = [
        "CRITERIA = " + repr({k: {"covers": v[0], "criterion_text": v[1], "requirement_text": v[2]}
                               for k, v in CRITERIA.items()}),
        "INTERFACE = " + repr(INTERFACE_TEXT),
        "",
        "",
        "def assemble_criterion(component_id, criterion_id, repo_root):",
        "    entry = CRITERIA[criterion_id]",
        "    return {",
        "        'component_id': component_id,",
        "        'criterion_id': criterion_id,",
        "        'covers': entry['covers'],",
        "        'criterion_text': entry['criterion_text'],",
        "        'requirement_text': entry['requirement_text'],",
        "        'interface': INTERFACE,",
        "        'glossary': 'Glossary text.',",
        "        'dependency_interfaces': {},",
        "        'testing': '',",
        "        'fixtures': {},",
        "    }",
        "",
    ]
    return "\n".join(lines)


def probe_source():
    lines = [
        "class ProbeReport:",
        "    def __init__(self):",
        "        self.ok = True",
        "        self.findings = []",
        "",
        "    def to_dict(self):",
        "        return {'ok': self.ok, 'findings': list(self.findings)}",
        "",
        "",
        "def probe(test_source, criterion_bundle, module_name, **kwargs):",
        "    return ProbeReport()",
        "",
    ]
    return "\n".join(lines)


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    write(comp / "component.md", "\n".join([
        "---",
        "id: comp-qux",
        "title: Qux",
        "status: draft",
        "owners: [test-team]",
        "depends_on: []",
        "realizes: [P-QUX]",
        "---",
        "",
        "# Qux",
        "",
        "## Purpose",
        "",
        "Returns its argument.",
        "",
    ]))
    write(comp / "constraints.md", "No constraints.\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    write(comp / "requirements" / "R-QUX-001.md", REQ_001)
    write(comp / "requirements" / "R-QUX-002.md", REQ_002)
    write(comp / "acceptance" / "AC-QUX-001.md", AC_001)
    write(comp / "acceptance" / "AC-QUX-002.md", AC_002)

    write(repo_root / "specs" / "product" / "qux.md", "\n".join([
        "---",
        "id: P-QUX",
        "title: Qux capability",
        "status: draft",
        "owners: [test-team]",
        "---",
        "",
        "# P-QUX",
        "",
        "Qux returns what it is given.",
        "",
    ]))
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nGlossary text.\n")

    write(repo_root / "gen" / SLUG / "qux.py", "\n".join([
        "def bar(x):",
        "    return x",
        "",
    ]))
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
          assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_callables(log_path):
    def judge(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("judge\n")
        return {"result": "pass", "rationale": "The interface is clear."}

    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("test_author\n")
        return {
            "component_id": COMPONENT_ID,
            "criterion_id": "AC-QUX-001",
            "model": "stand-in-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": GENERATED_TEST_SOURCE,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return judge, test_author


def read_log(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def test_verify_twice_gives_identical_reports(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "calls.log"
    judge, test_author = make_callables(log_path)

    first = verifier_orchestrator.verify(COMPONENT_ID, repo_root, judge, test_author)
    calls_after_first = read_log(log_path)

    second = verifier_orchestrator.verify(COMPONENT_ID, repo_root, judge, test_author)
    calls_after_second = read_log(log_path)

    # The injected callables were used, the same way, on both runs.
    assert len(calls_after_first) >= 1
    assert len(calls_after_second) == 2 * len(calls_after_first)
    assert calls_after_second[len(calls_after_first):] == calls_after_first

    first_dict = as_dict(first)
    second_dict = as_dict(second)

    # Sanity: the report is about our fixture and covers both criteria.
    assert field(first, "component_id") == COMPONENT_ID
    ids = sorted(field(c, "id") for c in field(first, "criteria"))
    assert ids == ["AC-QUX-001", "AC-QUX-002"]

    # Then: the two VerificationReports are identical.
    assert first_dict == second_dict
    assert json.dumps(first_dict, sort_keys=True, default=str) == json.dumps(
        second_dict, sort_keys=True, default=str
    )
    assert field(first, "overall") == field(second, "overall")
    assert field(first, "criteria") == field(second, "criteria")
    assert field(first, "requirement_results") == field(second, "requirement_results")
    assert field(first, "mutation_score") == field(second, "mutation_score")
    assert field(first, "mutation_survivors") == field(second, "mutation_survivors")
    assert field(first, "assets") == field(second, "assets")
    assert field(first, "containment") == field(second, "containment")