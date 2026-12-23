# hotdocs-criterion: sha256:97140a89d9ca498b7c3fdb3dcbb5d7d85a66d3d962f05809681c7b31ce54e953
import json
from pathlib import Path

import verifier_orchestrator


VALID_RESULTS = ("pass", "fail", "skipped")
VALID_OVERALL = ("pass", "fail")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": "Given the qux module\nWhen it is imported\nThen nothing fails",
        "requirement_text": "**R-QUX-001** — The qux module MUST be importable.",
        "interface": "# Library\n\nThe module qux declares no callables.",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    return (
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    result = dict(BUNDLE)\n"
        "    result['component_id'] = component_id\n"
        "    result['criterion_id'] = criterion_id\n"
        "    return result\n"
    )


def probe_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return ProbeReport()\n"
    )


def build_fixture(repo_root, log_dir):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component for verification.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** — The qux module MUST be importable.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "The module qux declares no callables.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the qux module\n"
        "When it is imported\n"
        "Then nothing fails\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux exists.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        probe_source(log_dir / "probe.log"),
    )


def make_test_author(log_path):
    content = "def test_qux_module_is_importable():\n    assert True\n"

    def test_author_stub(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("author\n")
        return {
            "component_id": "comp-qux",
            "criterion_id": "AC-QUX-001",
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": content,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author_stub


def check_report_dict(d):
    assert isinstance(d, dict)
    assert d["component_id"] == "comp-qux"

    criteria = d["criteria"]
    assert isinstance(criteria, list)
    assert len(criteria) == 1
    entry = criteria[0]
    assert entry["id"] == "AC-QUX-001"
    assert entry["result"] in VALID_RESULTS

    assert "mutation_score" in d
    score = d["mutation_score"]
    assert score is None or isinstance(score, (int, float))

    assert "interface_drift" in d
    assert isinstance(d["interface_drift"], bool)

    assert d["overall"] in VALID_OVERALL


def test_verify_produces_exactly_one_report(tmp_path):
    repo_root = tmp_path / "repo"
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    repo_root.mkdir()
    build_fixture(repo_root, log_dir)
    author_log = log_dir / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(author_log)
    )

    # Exactly one report object, not a collection of reports.
    assert report is not None
    assert not isinstance(report, (list, tuple, set))
    assert hasattr(report, "to_dict")

    overall = field(report, "overall")
    criteria = field(report, "criteria")
    assert overall in VALID_OVERALL
    assert isinstance(criteria, list)
    assert len(criteria) == 1
    assert field(criteria[0], "id") == "AC-QUX-001"
    assert field(criteria[0], "result") in VALID_RESULTS

    d = report.to_dict()
    check_report_dict(d)
    assert d["overall"] == overall
    assert [c["id"] for c in d["criteria"]] == ["AC-QUX-001"]
    # The report is one JSON-serializable document.
    assert json.loads(json.dumps(d))["component_id"] == "comp-qux"


def test_cli_json_prints_exactly_one_report(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    repo_root.mkdir()
    build_fixture(repo_root, log_dir)

    code = verifier_orchestrator.main(
        ["comp-qux", "--repo-root=" + str(repo_root), "--format=json"]
    )
    out = capsys.readouterr().out

    assert code in (0, 1)
    # The whole of stdout is exactly one JSON document.
    d = json.loads(out)
    check_report_dict(d)
    assert (code == 0) == (d["overall"] == "pass")