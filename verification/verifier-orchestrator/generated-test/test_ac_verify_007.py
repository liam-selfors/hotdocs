# hotdocs-criterion: sha256:fa8fb965c5a85e52bcbbde1e80c2d58b4e299a5d04f17d8aa3079dc94ef2f8aa
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


SLUG = "widget"
COMPONENT_ID = "comp-" + SLUG
MODULE = "widget"
CRITERION_ID = "AC-WIDGET-001"
REQUIREMENT_ID = "R-WIDGET-001"

CRITERION_TEXT = (
    "Given a widget module\n"
    "When its test runs\n"
    "Then the test passes"
)
REQUIREMENT_TEXT = "**R-WIDGET-001** — The widget module MUST exist."
INTERFACE_TEXT = "# Library\n\nThe module `widget` declares no callables."
GLOSSARY_TEXT = "# Glossary"
TESTING_TEXT = ""


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_dict():
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": REQUIREMENT_ID,
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": TESTING_TEXT,
        "fixtures": {},
    }


def header_line():
    bundle = bundle_dict()
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_fixture(repo_root, log_path):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component for verification.\n",
    )
    write(comp / "requirements" / (REQUIREMENT_ID + ".md"),
          "# " + REQUIREMENT_ID + "\n\n" + REQUIREMENT_TEXT + "\n")
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n" + CRITERION_TEXT + "\n```\n",
    )
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        repo_root / "specs" / "product" / "P-WIDGET.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# Widget capability\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")

    # Code under test: an empty module (no mutation sites, no callables).
    write(repo_root / "gen" / SLUG / (MODULE + ".py"), "")

    # Stand-in spec-bundle-assembler.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle_dict()) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
    )

    # Stand-in test-probe: always ok, no findings.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n",
    )

    # A committed generated test with a correct header, so no authoring is needed.
    write(
        repo_root / "verification" / SLUG / "generated-test" / "test_ac_widget_001.py",
        header_line() + "\n"
        "\n"
        "def test_widget_passes():\n"
        "    assert True\n",
    )


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/widget/generated-test/test_ac_widget_001.py",
                "content": "def test_widget_passes():\n    assert True\n",
            },
        }
    return test_author


def check_report_dict(d):
    assert isinstance(d, dict)
    assert d["component_id"] == COMPONENT_ID
    for key in ("criteria", "mutation_score", "interface_drift", "overall"):
        assert key in d, key
    criteria = d["criteria"]
    assert isinstance(criteria, list)
    assert [c["id"] for c in criteria] == [CRITERION_ID]
    assert criteria[0]["result"] in ("pass", "fail", "skipped")
    assert d["mutation_score"] is None or isinstance(d["mutation_score"], (int, float))
    assert isinstance(d["interface_drift"], bool)
    assert d["overall"] in ("pass", "fail")


def test_verify_produces_exactly_one_report(tmp_path, monkeypatch, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    build_fixture(repo_root, log_path)
    monkeypatch.chdir(repo_root)

    report = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, test_author=make_test_author(log_path)
    )

    # Exactly one report: a single object, not a collection of reports.
    assert report is not None
    assert not isinstance(report, (list, tuple, set))
    assert field(report, "component_id") == COMPONENT_ID

    criteria = field(report, "criteria")
    assert isinstance(criteria, list)
    assert len(criteria) == 1
    assert field(criteria[0], "id") == CRITERION_ID
    assert field(criteria[0], "result") in ("pass", "fail", "skipped")

    score = field(report, "mutation_score")
    assert score is None or isinstance(score, (int, float))
    assert isinstance(field(report, "interface_drift"), bool)
    assert field(report, "overall") in ("pass", "fail")

    as_dict = report.to_dict()
    check_report_dict(as_dict)
    assert as_dict["overall"] == field(report, "overall")
    json.dumps(as_dict)

    # The CLI's JSON form is exactly one JSON document holding the report.
    capsys.readouterr()
    code = verifier_orchestrator.main(
        [COMPONENT_ID, "--repo-root", str(repo_root), "--format=json"]
    )
    out = capsys.readouterr().out
    doc = json.loads(out)  # raises if stdout holds more than one document
    check_report_dict(doc)
    assert code == (0 if doc["overall"] == "pass" else 1)