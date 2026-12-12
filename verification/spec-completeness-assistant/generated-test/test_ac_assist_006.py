# hotdocs-criterion: sha256:d76dd3e1f81b01a0b707bd5846307b8d3453d72df086c357e2b4b7af46823001
"""AC-ASSIST-006: assist never gates anything.

Given a fixture component whose depends_on does not include
comp-spec-completeness-assistant, with stand-ins for all four dependencies
(lint returning no findings, a blast radius of that component, and a check
whose to_dict() is {}), assist(["comp-<slug>"], repo_root) with no model
returns a CompletenessReport normally rather than raising, and the report's
public members are exactly its eight fields and to_dict().
"""

import dataclasses
from pathlib import Path

import spec_completeness_assistant


SLUG = "widget"
COMPONENT_ID = "comp-" + SLUG

EIGHT_FIELDS = [
    "lint_findings",
    "halted",
    "predicted_blast_radius",
    "criterion_reviews",
    "completeness_score",
    "completeness_rationale",
    "redundancy_flags",
    "degraded",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root):
    comp_dir = repo_root / "specs" / "components" / SLUG
    _write(
        comp_dir / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/widget/\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "A fixture component.\n",
    )
    _write(
        comp_dir / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** \u2014 The widget MUST return its input unchanged.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given an input x\n"
        "When the widget runs on x\n"
        "Then it returns x\n"
        "```\n",
    )


def _write_stand_ins(repo_root, log_path):
    log = repr(str(log_path))

    _write(
        repo_root / "gen" / "spec-linter" / "spec_linter.py",
        "def _log(line):\n"
        "    with open(" + log + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def lint(paths, repo_root, strict=False, judge=None):\n"
        "    _log('lint')\n"
        "    return {\n"
        "        'findings': [],\n"
        "        'summary': {'hard_failures': 0, 'warnings': 0, 'skipped': 0},\n"
        "    }\n",
    )

    _write(
        repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py",
        "def _log(line):\n"
        "    with open(" + log + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    _log('compute_blast_radius')\n"
        "    return {\n"
        "        'impacted': [\n"
        "            {'component_id': " + repr(COMPONENT_ID) + ", 'reason': 'direct', 'via': None},\n"
        "        ],\n"
        "        'precondition_error': None,\n"
        "    }\n",
    )

    _write(
        repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py",
        "def _log(line):\n"
        "    with open(" + log + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "class _Report:\n"
        "    def to_dict(self):\n"
        "        return {}\n"
        "\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None,\n"
        "          write_proposals=False):\n"
        "    _log('check')\n"
        "    return _Report()\n"
        "\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    _log('glossary_judge')\n"
        "\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "\n"
        "    return judge\n",
    )

    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def _log(line):\n"
        "    with open(" + log + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def complete(prompt, model, backend=None, **params):\n"
        "    _log('complete')\n"
        "    return {\n"
        "        'text': None,\n"
        "        'model': model,\n"
        "        'backend': 'mock',\n"
        "        'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        "    }\n",
    )


def test_ac_assist_006_report_returned_and_only_descriptive(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _build_fixture(repo_root)
    _write_stand_ins(repo_root, log_path)

    # The fixture component does not list this component in depends_on.
    component_text = (
        repo_root / "specs" / "components" / SLUG / "component.md"
    ).read_text(encoding="utf-8")
    assert "comp-spec-completeness-assistant" not in component_text

    # Returns normally rather than raising.
    report = spec_completeness_assistant.assist([COMPONENT_ID], repo_root)

    assert report is not None
    assert type(report).__name__ == "CompletenessReport"

    # It is a dataclass whose fields are exactly the eight, in order.
    assert dataclasses.is_dataclass(report)
    assert [f.name for f in dataclasses.fields(report)] == EIGHT_FIELDS

    # Public members are exactly the eight fields and to_dict().
    public_members = {name for name in dir(report) if not name.startswith("_")}
    assert public_members == set(EIGHT_FIELDS) | {"to_dict"}

    # Every field is readable, and to_dict() is callable and holds every field.
    for name in EIGHT_FIELDS:
        field(report, name)
    assert callable(getattr(report, "to_dict"))
    as_dict = report.to_dict()
    assert isinstance(as_dict, dict)
    for name in EIGHT_FIELDS:
        assert name in as_dict