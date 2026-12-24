# hotdocs-criterion: sha256:bd5936b243591d3c6a168681b31ea5783ac7940273df63fe8e94f445f0e38a4f
import importlib.util
import io
import json
import shutil
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
CRITERION_IDS = ["AC-QUX-001", "AC-QUX-002"]
REPORT_KEYS = [
    "component_id",
    "criteria",
    "requirement_results",
    "interface_drift",
    "interface_drift_findings",
    "mutation_score",
    "mutation_error",
    "mutation_threshold",
    "mutation_mutants",
    "mutation_killed",
    "mutation_survivors",
    "assets",
    "drivers",
    "overall",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(root):
    write(
        root / "specs" / "glossary.md",
        "# Glossary\n\n- **Qux** - a fixture term.\n",
    )
    write(
        root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "A fixture capability.\n",
    )
    comp = root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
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
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `qux` exposes no callables.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - This component MUST import cleanly.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - This component MUST be documented clearly.\n",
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
        "Then no error is raised\n"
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
        "Given the qux interface\n"
        "When it is read\n"
        "Then it is clear\n"
        "```\n",
    )

    # Code under test: empty module, no mutation sites.
    write(root / "gen" / SLUG / "qux.py", "")

    # Stand-in spec-bundle-assembler.
    write(
        root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    covers = 'R-QUX-' + criterion_id.split('-')[-1]\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': covers,\n"
        "        'criterion_text': 'Given the qux module When it is imported Then no error is raised',\n"
        "        'requirement_text': 'This component MUST import cleanly.',\n"
        "        'interface': '# Library',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )

    # Stand-in test-probe that accepts every test.
    write(
        root / "gen" / "test-probe" / "test_probe.py",
        "class _ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _ProbeReport()\n",
    )

    # Supply the criterion compiler in repo_root when available.
    live = (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    if src.is_dir():
        shutil.copytree(src, root / "pipeline" / "criterion-compiler")


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": "def test_imports():\n    assert True\n",
            },
        }

    return test_author


def assert_report_shape(data):
    for key in REPORT_KEYS:
        assert key in data, "report lacks " + repr(key)
    assert data["component_id"] == COMPONENT_ID
    criteria = data["criteria"]
    assert isinstance(criteria, list)
    ids = [c["id"] for c in criteria]
    assert sorted(ids) == sorted(CRITERION_IDS)
    assert len(ids) == len(set(ids))
    for c in criteria:
        assert c["result"] in ("pass", "fail", "skipped")
    ms = data["mutation_score"]
    assert ms is None or isinstance(ms, (int, float))
    assert isinstance(data["interface_drift"], bool)
    assert isinstance(data["interface_drift_findings"], list)
    assert isinstance(data["assets"], list)
    assert data["overall"] in ("pass", "fail")


def test_verify_produces_one_report(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    build_fixture(root)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        COMPONENT_ID, root, judge=None, test_author=make_test_author(log_path)
    )

    # Exactly one report: a single object, not a collection of reports.
    assert not isinstance(report, (list, tuple))
    for name in ("criteria", "mutation_score", "interface_drift", "overall"):
        assert has_field(report, name), "report lacks " + repr(name)

    criteria = field(report, "criteria")
    assert isinstance(criteria, list)
    assert sorted(field(c, "id") for c in criteria) == sorted(CRITERION_IDS)
    for c in criteria:
        assert field(c, "result") in ("pass", "fail", "skipped")
    assert isinstance(field(report, "interface_drift"), bool)
    ms = field(report, "mutation_score")
    assert ms is None or isinstance(ms, (int, float))
    assert field(report, "overall") in ("pass", "fail")

    data = report.to_dict()
    assert isinstance(data, dict)
    assert_report_shape(data)
    assert data["overall"] == field(report, "overall")
    # The JSON form is serializable as one document.
    json.loads(json.dumps(data))


def test_cli_json_prints_exactly_one_report(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    build_fixture(root)

    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = verifier_orchestrator.main(
            [COMPONENT_ID, "--repo-root", str(root), "--format=json"]
        )

    assert rc in (0, 1), err.getvalue()
    text = out.getvalue()
    # json.loads raises on trailing content, so this checks exactly one document.
    data = json.loads(text)
    assert isinstance(data, dict)
    assert_report_shape(data)
    assert (rc == 0) == (data["overall"] == "pass")