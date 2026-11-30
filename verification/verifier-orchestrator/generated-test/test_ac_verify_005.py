# hotdocs-criterion: sha256:c45bc3b4e5f604aef0b3e739f4ae4b8169d381175c09a780df46577dbcf675b2
"""AC-VERIFY-005: a skipped llm-judge criterion alone never causes fail.

Fixture: an unsealed component whose only generated-test criterion passes,
whose module has no mutation site (so its tests kill every mutant: score
1.0), whose interface declares nothing (no drift), and whose only llm-judge
criterion is skipped because no judge is injected.  verify's overall
verdict must be pass.
"""

from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "`" * 3


def probe_stub_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {" + repr("ok") + ": self.ok, " + repr("findings") + ": list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, " + repr("a") + ", encoding=" + repr("utf-8") + ") as fh:\n"
        "        fh.write(" + repr("probe") + " + " + repr("\n") + ")\n"
        "    return ProbeReport()\n"
    )


def assembler_stub_source(repo_root, log_path):
    return (
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, " + repr("a") + ", encoding=" + repr("utf-8") + ") as fh:\n"
        "        fh.write(str(criterion_id) + " + repr("\n") + ")\n"
        "    root = Path(repo_root)\n"
        "    slug = component_id[len(" + repr("comp-") + "):] if component_id.startswith(" + repr("comp-") + ") else component_id\n"
        "    comp = root / " + repr("specs") + " / " + repr("components") + " / slug\n"
        "    criterion_text = (comp / " + repr("acceptance") + " / (criterion_id + " + repr(".md") + ")).read_text(encoding=" + repr("utf-8") + ")\n"
        "    covers = " + repr("") + "\n"
        "    for line in criterion_text.splitlines():\n"
        "        if line.startswith(" + repr("Covers:") + "):\n"
        "            covers = line.split(" + repr(":") + ", 1)[1].strip()\n"
        "            break\n"
        "    req = comp / " + repr("requirements") + " / (covers + " + repr(".md") + ")\n"
        "    requirement_text = req.read_text(encoding=" + repr("utf-8") + ") if req.is_file() else " + repr("") + "\n"
        "    interface = (comp / " + repr("interface") + " / " + repr("library.md") + ").read_text(encoding=" + repr("utf-8") + ")\n"
        "    glossary_path = root / " + repr("specs") + " / " + repr("glossary.md") + "\n"
        "    glossary = glossary_path.read_text(encoding=" + repr("utf-8") + ") if glossary_path.is_file() else " + repr("") + "\n"
        "    return {\n"
        "        " + repr("component_id") + ": component_id,\n"
        "        " + repr("criterion_id") + ": criterion_id,\n"
        "        " + repr("covers") + ": covers,\n"
        "        " + repr("criterion_text") + ": criterion_text,\n"
        "        " + repr("requirement_text") + ": requirement_text,\n"
        "        " + repr("interface") + ": interface,\n"
        "        " + repr("glossary") + ": glossary,\n"
        "        " + repr("dependency_interfaces") + ": {},\n"
        "        " + repr("testing") + ": " + repr("") + ",\n"
        "    }\n"
    )


def build_fixture(repo_root):
    logs = repo_root / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    probe_log = logs / "probe.log"
    assembler_log = logs / "assembler.log"

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** — the fixture component's subject.\n",
    )
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget Capability\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "---\n"
        "\n"
        "# Widget Capability\n"
        "\n"
        "A fixture capability realized by comp-widget.\n",
    )

    comp = repo_root / "specs" / "components" / "widget"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component for verifier tests.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `widget` exposes no functions.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n**R-WIDGET-001** — Arithmetic checks MUST hold.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-002.md",
        "# R-WIDGET-002\n\n**R-WIDGET-002** — The widget's documentation MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given the widget fixture\n"
        "When a test checks that one plus one is two\n"
        "Then the check passes\n"
        + FENCE + "\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-002.md",
        "# AC-WIDGET-002\n"
        "\n"
        "Covers: R-WIDGET-002\n"
        "Kind: llm-judge\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given the widget documentation\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        + FENCE + "\n",
    )

    # Code under test: an empty module, so no mutation site exists.
    write(repo_root / "gen" / "widget" / "widget.py", "")

    # Stand-ins for dependencies.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        probe_stub_source(probe_log),
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_stub_source(repo_root, assembler_log),
    )
    return logs


PASSING_TEST = (
    "def test_one_plus_one():\n"
    "    assert 1 + 1 == 2\n"
)


def make_test_author(log_path):
    def author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("author\n")
        criterion_id = bundle["criterion_id"] if isinstance(bundle, dict) else getattr(bundle, "criterion_id")
        component_id = bundle["component_id"] if isinstance(bundle, dict) else getattr(bundle, "component_id")
        return {
            "component_id": component_id,
            "criterion_id": criterion_id,
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/widget/generated-test/test_ac_widget_001.py",
                "content": PASSING_TEST,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return author


def test_skipped_llm_judge_alone_does_not_fail(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = build_fixture(repo_root)
    author_log = logs / "author.log"

    report = verifier_orchestrator.verify(
        "comp-widget",
        repo_root,
        judge=None,
        test_author=make_test_author(author_log),
    )

    criteria = {field(c, "id"): c for c in field(report, "criteria")}
    assert set(criteria) == {"AC-WIDGET-001", "AC-WIDGET-002"}, criteria

    # The Given clause holds for this fixture.
    gen_test = criteria["AC-WIDGET-001"]
    assert field(gen_test, "kind") == "generated-test"
    assert field(gen_test, "result") == "pass", gen_test
    assert author_log.is_file() and author_log.read_text(encoding="utf-8").count("author") >= 1

    judged = criteria["AC-WIDGET-002"]
    assert field(judged, "kind") == "llm-judge"
    assert field(judged, "result") == "skipped", judged

    assert field(report, "mutation_score") == 1.0, report
    assert field(report, "mutation_error") is None
    assert field(report, "interface_drift") is False

    # The Then clause: a skipped finding alone never causes fail.
    assert field(report, "overall") == "pass", report
    assert report.to_dict()["overall"] == "pass"