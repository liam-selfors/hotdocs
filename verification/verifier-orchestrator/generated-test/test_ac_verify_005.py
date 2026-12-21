# hotdocs-criterion: sha256:9cd567c49aafa98932e1e3f7175a57bfa8a99dcf4dc099a4869ca09e62095d1a
import shutil
from pathlib import Path

import verifier_orchestrator


SLUG = "widget-check"
COMPONENT_ID = "comp-" + SLUG
MODULE = "widget_check"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def acceptance_text(ac_id, r_id, kind, given, when, then):
    return (
        "# " + ac_id + "\n"
        "\n"
        "Covers: " + r_id + "\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given " + given + "\n"
        "When " + when + "\n"
        "Then " + then + "\n"
        "```\n"
    )


def build_fixture(repo_root, log_path):
    # Product capability the unsealed component realizes.
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [a]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "A widget capability.\n",
    )
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** — a thing.\n",
    )

    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget Check\n"
        "status: draft\n"
        "owners: [a]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget Check\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Checks widgets.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\nThe module `widget_check` exposes nothing callable.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n**R-WIDGET-001** — The module MUST import cleanly.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-002.md",
        "# R-WIDGET-002\n\n**R-WIDGET-002** — The spec MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        acceptance_text(
            "AC-WIDGET-001", "R-WIDGET-001", "generated-test",
            "the widget module", "it is imported", "nothing fails",
        ),
    )
    write(
        comp / "acceptance" / "AC-WIDGET-002.md",
        acceptance_text(
            "AC-WIDGET-002", "R-WIDGET-002", "llm-judge",
            "the widget spec", "it is read", "it is clear",
        ),
    )

    # Code under test: no mutation site at all, so every (zero) mutant is killed.
    write(repo_root / "gen" / SLUG / (MODULE + ".py"), "")

    # spec-bundle-assembler stand-in.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    covers = {'AC-WIDGET-001': 'R-WIDGET-001', 'AC-WIDGET-002': 'R-WIDGET-002'}.get(criterion_id, 'R-WIDGET-001')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': covers,\n"
        "        'criterion_text': 'Given x When y Then z',\n"
        "        'requirement_text': 'requirement',\n"
        "        'interface': 'interface',\n"
        "        'glossary': 'glossary',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "    }\n",
    )

    # test-probe stand-in: always sound.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )

    # Real criterion-compiler copied in, if present, so no fallback is relied on.
    live = (
        Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler"
    ).resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    if src.is_dir():
        shutil.copytree(
            src,
            repo_root / "pipeline" / "criterion-compiler",
            ignore=shutil.ignore_patterns("__pycache__"),
        )


def make_author(log_path):
    content = "def test_widget_imports_cleanly():\n    assert True\n"

    def author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/" + SLUG + "/generated-test/test_ac_widget_001.py",
                "content": content,
            },
        }

    return author


def test_skipped_llm_judge_alone_does_not_fail_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    build_fixture(repo_root, log_path)

    report = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, judge=None, test_author=make_author(log_path)
    )

    criteria = field(report, "criteria")
    by_id = {field(c, "id"): c for c in criteria}

    # Given: every generated-test criterion passes.
    assert "AC-WIDGET-001" in by_id, criteria
    gen_c = by_id["AC-WIDGET-001"]
    assert field(gen_c, "kind") == "generated-test"
    assert field(gen_c, "result") == "pass", gen_c
    for c in criteria:
        if field(c, "kind") in ("compiled", "generated-test"):
            assert field(c, "result") == "pass", c

    # Given: the only llm-judge criterion is skipped.
    assert "AC-WIDGET-002" in by_id, criteria
    judge_c = by_id["AC-WIDGET-002"]
    assert field(judge_c, "kind") == "llm-judge"
    assert field(judge_c, "result") == "skipped", judge_c

    # Given: no interface drift, and every mutant killed.
    assert field(report, "interface_drift") is False, field(report, "interface_drift_findings")
    assert field(report, "mutation_score") == 1.0, (
        field(report, "mutation_score"),
        field(report, "mutation_error"),
    )

    # Then: the overall verdict is pass.
    assert field(report, "overall") == "pass"
    assert report.to_dict()["overall"] == "pass"