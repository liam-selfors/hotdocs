# hotdocs-criterion: sha256:0ec203eb99aa1ed744fec828870f393a4394b8c5ea6d5b61fd0f8b2a4357971a
import importlib.util
import sys
from pathlib import Path

import spec_linter


CLEAN_CORPUS = {
    'specs/product/foo.md': (
        '---\n'
        'id: P-FOO\n'
        'title: Foo works\n'
        'status: draft\n'
        'owners: [team-a]\n'
        '---\n'
        '\n'
        '# Foo works\n'
        '\n'
        '## Purpose\n'
        '\n'
        'A foo can be made.\n'
        '\n'
        '### CS-FOO-001\n'
        'Covers: P-FOO\n'
        'Kind: generated-test\n'
        '\n'
        '```gherkin\n'
        'Given nothing\n'
        'When a foo is made\n'
        'Then it exists\n'
        '```\n'
    ),
    'specs/components/foo/component.md': (
        '---\n'
        'id: comp-foo\n'
        'title: Foo\n'
        'status: draft\n'
        'owners: [team-a]\n'
        'depends_on: []\n'
        'realizes: [P-FOO]\n'
        'sealed: false\n'
        '---\n'
        '\n'
        '# Foo\n'
        '\n'
        '## Purpose\n'
        '\n'
        'Makes a foo.\n'
        '\n'
        '## Scope\n'
        '\n'
        '**In scope:** making a foo. **Out of scope:** everything else.\n'
        '\n'
        '## Definitions\n'
        '\n'
        'No deltas from `specs/glossary.md`.\n'
        '\n'
        '## Behavior\n'
        '\n'
        'See `requirements/`.\n'
        '\n'
        '## Interfaces\n'
        '\n'
        'See `interface/`.\n'
        '\n'
        '## Data\n'
        '\n'
        'None.\n'
        '\n'
        '## Acceptance criteria\n'
        '\n'
        'See `acceptance/`.\n'
        '\n'
        '## Non-functional constraints\n'
        '\n'
        'See `constraints.md`.\n'
        '\n'
        '## Open questions\n'
        '\n'
        'None.\n'
        '\n'
        '## Change log\n'
        '\n'
        '- Initial draft.\n'
    ),
    'specs/components/foo/requirements/R-FOO-001.md': (
        '# R-FOO-001\n'
        '\n'
        '**R-FOO-001** — `make_foo()` MUST return the string `"foo"`.\n'
    ),
    'specs/components/foo/interface/library.md': (
        '# Library\n'
        '\n'
        'One module file, `foo.py`.\n'
        '\n'
        '```\n'
        'make_foo() -> str\n'
        '```\n'
    ),
    'specs/components/foo/acceptance/AC-FOO-001.md': (
        '# AC-FOO-001\n'
        '\n'
        'Covers: R-FOO-001\n'
        'Kind: generated-test\n'
        '\n'
        '```gherkin\n'
        'Given nothing\n'
        'When make_foo() is called\n'
        'Then the result is "foo"\n'
        '```\n'
    ),
    'specs/components/foo/constraints.md': (
        '# Foo — Non-Functional Constraints\n'
        '\n'
        '- **Pure.** No I/O.\n'
    ),
}


def write_corpus(repo_root, changes=None):
    files = {**CLEAN_CORPUS, **(changes or {})}
    for rel, text in files.items():
        if text is not None:
            path = repo_root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")


NODE_COLUMNS = ["id", "title", "status", "kind", "owner_component_id"]
EDGE_COLUMNS = ["source_id", "target_id", "edge_type"]


def nodes(*rows):
    return {"columns": {c: "VARCHAR" for c in NODE_COLUMNS},
            "rows": [dict(zip(NODE_COLUMNS, r)) for r in rows]}


def edges(*rows):
    return {"columns": {c: "VARCHAR" for c in EDGE_COLUMNS},
            "rows": [dict(zip(EDGE_COLUMNS, r)) for r in rows]}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _bar_component_md():
    return (
        CLEAN_CORPUS['specs/components/foo/component.md']
        .replace('id: comp-foo\n', 'id: comp-bar\n')
        .replace('title: Foo\n', 'title: Bar\n')
        .replace('# Foo\n', '# Bar\n')
        .replace('Makes a foo.', 'Makes a bar.')
        .replace('making a foo.', 'making a bar.')
    )


def _acceptance(ac_id, covers, subject):
    return (
        '# ' + ac_id + '\n'
        '\n'
        'Covers: ' + covers + '\n'
        'Kind: generated-test\n'
        '\n'
        '```gherkin\n'
        'Given nothing\n'
        'When ' + subject + ' is called\n'
        'Then the result is "bar"\n'
        '```\n'
    )


SCENARIO_CHANGES = {
    # comp-foo: R-FOO-001 with no acceptance file covering it.
    'specs/components/foo/acceptance/AC-FOO-001.md': None,
    # comp-bar: R-BAR-001 covered by AC-BAR-001; AC-BAR-002 covers R-BAR-999.
    'specs/components/bar/component.md': _bar_component_md(),
    'specs/components/bar/requirements/R-BAR-001.md': (
        '# R-BAR-001\n'
        '\n'
        '**R-BAR-001** — `make_bar()` MUST return the string `"bar"`.\n'
    ),
    'specs/components/bar/interface/library.md': (
        '# Library\n'
        '\n'
        'One module file, `bar.py`.\n'
        '\n'
        '```\n'
        'make_bar() -> str\n'
        '```\n'
    ),
    'specs/components/bar/acceptance/AC-BAR-001.md': _acceptance(
        'AC-BAR-001', 'R-BAR-001', 'make_bar()'),
    'specs/components/bar/acceptance/AC-BAR-002.md': _acceptance(
        'AC-BAR-002', 'R-BAR-999', 'make_bar() again'),
    'specs/components/bar/constraints.md': (
        '# Bar — Non-Functional Constraints\n'
        '\n'
        '- **Pure.** No I/O.\n'
    ),
}


def test_lint_reports_only_expected_traceability_findings(tmp_path):
    repo_root = tmp_path
    write_corpus(repo_root, SCENARIO_CHANGES)

    report = spec_linter.lint(None, repo_root)
    findings = list(field(report, "findings"))

    trace = [f for f in findings
             if field(f, "rule_id") in ("R-LINT-008", "R-LINT-009")]
    assert len(trace) == 2, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in trace
    ]

    r008 = [f for f in trace if field(f, "rule_id") == "R-LINT-008"]
    r009 = [f for f in trace if field(f, "rule_id") == "R-LINT-009"]
    assert len(r008) == 1
    assert len(r009) == 1

    f8 = r008[0]
    assert field(f8, "severity") == "fail"
    assert ("R-FOO-001" in field(f8, "message")
            or str(field(f8, "file")).endswith("R-FOO-001.md"))
    assert "R-BAR-001" not in field(f8, "message")

    f9 = r009[0]
    assert field(f9, "severity") == "fail"
    assert ("AC-BAR-002" in field(f9, "message")
            or str(field(f9, "file")).endswith("AC-BAR-002.md"))
    assert "R-BAR-999" in field(f9, "message")

    assert field(report, "hard_failures") >= 2


SCENARIO_NODES = nodes(
    ("P-FOO", "Foo works", "draft", "capability", None),
    ("CS-FOO-001", None, None, "capability_scenario", None),
    ("comp-foo", "Foo", "draft", "component", None),
    ("comp-bar", "Bar", "draft", "component", None),
    ("R-FOO-001", None, None, "requirement", "comp-foo"),
    ("R-BAR-001", None, None, "requirement", "comp-bar"),
    ("AC-BAR-001", None, None, "acceptance", "comp-bar"),
    ("AC-BAR-002", None, None, "acceptance", "comp-bar"),
)

SCENARIO_EDGES = edges(
    ("comp-foo", "P-FOO", "realizes"),
    ("comp-bar", "P-FOO", "realizes"),
    ("CS-FOO-001", "P-FOO", "covers"),
    ("AC-BAR-001", "R-BAR-001", "covers"),
    ("AC-BAR-002", "R-BAR-999", "covers"),
)


def test_uncovered_requirements_query_over_nodes_edges(asset_runner):
    run = asset_runner("sql/rules.sql")
    rows = run("uncovered_requirements",
               [{}, {"nodes": SCENARIO_NODES, "edges": SCENARIO_EDGES}])
    assert rows == [{"id": "R-FOO-001", "owner_component_id": "comp-foo"}]


def test_dangling_covers_query_over_nodes_edges(asset_runner):
    run = asset_runner("sql/rules.sql")
    rows = run("dangling_covers",
               [{}, {"nodes": SCENARIO_NODES, "edges": SCENARIO_EDGES}])
    assert rows == [{
        "source_id": "AC-BAR-002",
        "target_id": "R-BAR-999",
        "owner_component_id": "comp-bar",
    }]