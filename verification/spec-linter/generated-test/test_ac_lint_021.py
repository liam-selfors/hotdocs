# hotdocs-criterion: sha256:b38d320dbe4f75e2803eeaf98d4627d04b93a1a034a435fe422c511ac0a1f25b
"""AC-LINT-021: R-LINT-008 / R-LINT-009 are the named queries
`uncovered_requirements` and `dangling_covers` over nodes/edges.

Given comp-foo has R-FOO-001 with no covering criterion, and comp-bar has
R-BAR-001 covered by AC-BAR-001 plus AC-BAR-002 covering the nonexistent
R-BAR-999, the linter's only R-LINT-008/009 findings are a fail R-LINT-008
for R-FOO-001 and a fail R-LINT-009 for AC-BAR-002, and the rules' SQL
queries over nodes/edges yield exactly those rows.
"""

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


BAR_COMPONENT = (
    CLEAN_CORPUS['specs/components/foo/component.md']
    .replace('id: comp-foo\n', 'id: comp-bar\n')
    .replace('title: Foo\n', 'title: Bar\n')
    .replace('# Foo\n', '# Bar\n')
    .replace('Makes a foo.\n', 'Makes a bar.\n')
    .replace('making a foo.', 'making a bar.')
)

CHANGES = {
    # comp-foo: R-FOO-001 stays, but no acceptance file covers it.
    'specs/components/foo/acceptance/AC-FOO-001.md': None,
    # comp-bar: exactly one requirement, covered once, plus a dangling criterion.
    'specs/components/bar/component.md': BAR_COMPONENT,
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
    'specs/components/bar/acceptance/AC-BAR-001.md': (
        '# AC-BAR-001\n'
        '\n'
        'Covers: R-BAR-001\n'
        'Kind: generated-test\n'
        '\n'
        '```gherkin\n'
        'Given nothing\n'
        'When make_bar() is called\n'
        'Then the result is "bar"\n'
        '```\n'
    ),
    'specs/components/bar/acceptance/AC-BAR-002.md': (
        '# AC-BAR-002\n'
        '\n'
        'Covers: R-BAR-999\n'
        'Kind: generated-test\n'
        '\n'
        '```gherkin\n'
        'Given nothing\n'
        'When make_bar() is called twice\n'
        'Then both results are "bar"\n'
        '```\n'
    ),
    'specs/components/bar/constraints.md': (
        '# Bar — Non-Functional Constraints\n'
        '\n'
        '- **Pure.** No I/O.\n'
    ),
}


def _traceability_findings(report):
    return [
        f for f in field(report, "findings")
        if field(f, "rule_id") in ("R-LINT-008", "R-LINT-009")
    ]


def _mentions(finding, text):
    return text in str(field(finding, "message")) or text in str(field(finding, "file"))


def test_lint_reports_only_expected_traceability_findings(tmp_path):
    write_corpus(tmp_path, CHANGES)

    report = spec_linter.lint(None, tmp_path)
    found = _traceability_findings(report)

    summary = [
        (field(f, "rule_id"), field(f, "severity"), field(f, "file"), field(f, "message"))
        for f in found
    ]
    assert len(found) == 2, summary

    forward = [f for f in found if field(f, "rule_id") == "R-LINT-008"]
    backward = [f for f in found if field(f, "rule_id") == "R-LINT-009"]
    assert len(forward) == 1, summary
    assert len(backward) == 1, summary

    f008 = forward[0]
    assert field(f008, "severity") == "fail"
    assert _mentions(f008, "R-FOO-001"), summary
    assert not _mentions(f008, "R-BAR-001"), summary

    f009 = backward[0]
    assert field(f009, "severity") == "fail"
    assert _mentions(f009, "AC-BAR-002"), summary
    assert not _mentions(f009, "AC-BAR-001"), summary

    # Both are fail-severity, so the run has hard failures.
    assert field(report, "hard_failures") >= 2


def _scenario_tables():
    return {
        "nodes": nodes(
            ("P-FOO", "Foo works", "draft", "capability", None),
            ("CS-FOO-001", None, None, "capability_scenario", None),
            ("comp-foo", "Foo", "draft", "component", None),
            ("comp-bar", "Bar", "draft", "component", None),
            ("R-FOO-001", None, None, "requirement", "comp-foo"),
            ("R-BAR-001", None, None, "requirement", "comp-bar"),
            ("AC-BAR-001", None, None, "acceptance", "comp-bar"),
            ("AC-BAR-002", None, None, "acceptance", "comp-bar"),
        ),
        "edges": edges(
            ("comp-foo", "P-FOO", "realizes"),
            ("comp-bar", "P-FOO", "realizes"),
            ("CS-FOO-001", "P-FOO", "covers"),
            ("AC-BAR-001", "R-BAR-001", "covers"),
            ("AC-BAR-002", "R-BAR-999", "covers"),
        ),
    }


def test_uncovered_requirements_query_yields_only_r_foo_001(asset_runner):
    run = asset_runner("sql/rules.sql")
    rows = run("uncovered_requirements", [{}, _scenario_tables()])
    assert rows == [{"id": "R-FOO-001", "owner_component_id": "comp-foo"}]


def test_dangling_covers_query_yields_only_ac_bar_002(asset_runner):
    run = asset_runner("sql/rules.sql")
    rows = run("dangling_covers", [{}, _scenario_tables()])
    assert rows == [
        {"source_id": "AC-BAR-002", "target_id": "R-BAR-999",
         "owner_component_id": "comp-bar"},
    ]