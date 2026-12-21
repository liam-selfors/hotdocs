# hotdocs-criterion: sha256:b7ce82faa523e11c3c9b667f0ce032c20a788346374974979b8d586af233b752
"""AC-VERIFY-007: verify produces exactly one VerificationReport holding
per-criterion results, mutation_score, interface_drift and overall."""

import json
from pathlib import Path

import verifier_orchestrator


SLUG = "widget"
COMPONENT_ID = "comp-" + SLUG
CRITERIA = {
    "AC-WIDGET-001": ("R-WIDGET-001", "generated-test"),
    "AC-WIDGET-002": ("R-WIDGET-002", "llm-judge"),
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    covers = {cid: cov for cid, (cov, _kind) in CRITERIA.items()}
    return (
        "COVERS = " + repr(covers) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': 'Given a widget When it runs Then it works',\n"
        "        'requirement_text': 'The widget MUST work.',\n"
        "        'interface': '# Library',\n"
        "        'glossary': '# Glossary',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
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


def build_fixture(root):
    write(
        root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** — a fixture thing.\n",
    )
    write(
        root / "specs" / "product" / "P-WIDGET.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Widget capability\n"
        "\n"
        "A user can use a widget.\n",
    )
    comp = root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `widget` documents no callables.\n",
    )
    for cid, (cov, kind) in CRITERIA.items():
        write(
            comp / "requirements" / (cov + ".md"),
            "# " + cov + "\n\n**" + cov + "** — The widget MUST work.\n",
        )
        write(
            comp / "acceptance" / (cid + ".md"),
            "# " + cid + "\n"
            "\n"
            "Covers: " + cov + "\n"
            "Kind: " + kind + "\n"
            "\n"
            "```gherkin\n"
            "Given a widget\n"
            "When it runs\n"
            "Then it works\n"
            "```\n",
        )
    write(root / "gen" / SLUG / "widget.py", "")
    write(
        root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_test_author(log_path):
    def author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        cid = field(bundle, "criterion_id")
        return {
            "component_id": COMPONENT_ID,
            "criterion_id": cid,
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/widget/generated-test/"
                + "test_" + cid.lower().replace("-", "_") + ".py",
                "content": "def test_ok():\n    assert True\n",
            },
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return author


def make_judge(log_path):
    def judge(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("judged\n")
        return {"result": "pass", "rationale": "fixture judge"}

    return judge


def check_report_dict(d):
    assert isinstance(d, dict)
    assert d["component_id"] == COMPONENT_ID

    criteria = d["criteria"]
    assert isinstance(criteria, list)
    ids = [c["id"] for c in criteria]
    assert sorted(ids) == sorted(CRITERIA), ids
    assert len(ids) == len(set(ids)), "each criterion appears exactly once"
    for c in criteria:
        assert c["result"] in ("pass", "fail", "skipped"), c
        cov, kind = CRITERIA[c["id"]]
        assert c["kind"] == kind
        assert c["covers"] == cov

    assert "mutation_score" in d
    ms = d["mutation_score"]
    assert ms is None or (isinstance(ms, (int, float)) and 0.0 <= ms <= 1.0), ms

    assert "interface_drift" in d
    assert isinstance(d["interface_drift"], bool)
    assert isinstance(d["interface_drift_findings"], list)
    assert (d["interface_drift_findings"] == []) == (d["interface_drift"] is False)

    assert "assets" in d
    assert isinstance(d["assets"], list)

    assert d["overall"] in ("pass", "fail")


def test_verify_returns_one_report_with_required_fields(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    build_fixture(root)
    log = tmp_path / "calls.log"

    report = verifier_orchestrator.verify(
        COMPONENT_ID,
        root,
        judge=make_judge(log),
        test_author=make_test_author(log),
    )

    # Exactly one report: a single object, not a collection of reports.
    assert report is not None
    assert not isinstance(report, (list, tuple, set))
    assert hasattr(report, "to_dict")

    d = report.to_dict()
    # The JSON form is one serializable document.
    json.loads(json.dumps(d))
    check_report_dict(d)

    # Attribute access agrees with the JSON form.
    assert field(report, "overall") == d["overall"]
    assert field(report, "mutation_score") == d["mutation_score"]
    assert field(report, "interface_drift") == d["interface_drift"]
    attr_ids = sorted(c["id"] for c in field(report, "criteria"))
    assert attr_ids == sorted(CRITERIA)


def test_cli_json_prints_exactly_one_report(tmp_path, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    build_fixture(root)

    code = verifier_orchestrator.main(
        [COMPONENT_ID, "--repo-root", str(root), "--format=json"]
    )
    out = capsys.readouterr().out
    assert code in (0, 1), code

    # json.loads fails on trailing data, so this checks one document only.
    d = json.loads(out)
    check_report_dict(d)
    assert code == (0 if d["overall"] == "pass" else 1)