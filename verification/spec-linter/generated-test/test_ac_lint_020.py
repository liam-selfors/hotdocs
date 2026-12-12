# hotdocs-criterion: sha256:1bd2a7015460f0ba0bc3b67c94cccb767ff67af14c855d2b70ea28dc2f11e5c4
import json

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


FOO_ROOT = 'specs/components/foo/component.md'

BAR_FILES = {
    'specs/components/bar/component.md': (
        '---\n'
        'id: comp-bar\n'
        'title: Bar\n'
        'status: draft\n'
        'owners: [team-a]\n'
        'depends_on: []\n'
        'realizes: [P-FOO]\n'
        'sealed: false\n'
        '---\n'
        '\n'
        '# Bar\n'
        '\n'
        '## Purpose\n'
        '\n'
        'Makes a bar.\n'
        '\n'
        '## Scope\n'
        '\n'
        '**In scope:** making a bar. **Out of scope:** everything else.\n'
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
    'specs/components/bar/interface/guarantees/G-BAR-001.md': (
        '# G-BAR-001\n'
        '\n'
        '**G-BAR-001** — `make_bar()` MUST always return the same value.\n'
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
    'specs/components/bar/constraints.md': (
        '# Bar — Non-Functional Constraints\n'
        '\n'
        '- **Pure.** No I/O.\n'
    ),
}


def _foo_root(depends_on):
    text = CLEAN_CORPUS[FOO_ROOT]
    replaced = text.replace(
        'depends_on: []\n',
        'depends_on: ' + depends_on + '\n'
        'depends_on_guarantees: [G-BAR-001]\n',
    )
    assert replaced != text
    return replaced


def _build(repo_root, depends_on):
    changes = dict(BAR_FILES)
    changes[FOO_ROOT] = _foo_root(depends_on)
    write_corpus(repo_root, changes)


def _r018(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-018"]


def test_control_guarantee_with_owner_listed_passes(tmp_path):
    _build(tmp_path, '[comp-bar]')
    report = spec_linter.lint(None, tmp_path)
    assert _r018(report) == []
    assert field(report, "hard_failures") == 0


def test_unlisted_guarantee_owner_fails_r_lint_018(tmp_path):
    _build(tmp_path, '[]')
    report = spec_linter.lint(None, tmp_path)
    found = _r018(report)
    assert found, "expected an R-LINT-018 finding"
    fails = [f for f in found if field(f, "severity") == "fail"]
    assert len(fails) == 1
    assert field(fails[0], "file").replace("\\", "/").endswith(
        "specs/components/foo/component.md")
    assert field(report, "hard_failures") >= 1


def test_cli_exits_1_and_reports_r_lint_018(tmp_path, capsys):
    _build(tmp_path, '[]')
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    rules = [(f["rule_id"], f["severity"]) for f in doc["findings"]]
    assert ("R-LINT-018", "fail") in rules
    assert doc["summary"]["hard_failures"] >= 1


def test_guarantee_references_query_unlisted(asset_runner):
    run = asset_runner("sql/rules.sql")
    result = run("guarantee_references", [{}, {
        "nodes": nodes(
            ("comp-foo", "Foo", "draft", "component", None),
            ("comp-bar", "Bar", "draft", "component", None),
            ("G-BAR-001", None, None, "guarantee", "comp-bar"),
        ),
        "edges": edges(
            ("comp-foo", "G-BAR-001", "depends_on_guarantees"),
        ),
    }])
    assert result == [{
        "source_id": "comp-foo",
        "target_id": "G-BAR-001",
        "guarantee_id": "G-BAR-001",
        "owner_component_id": "comp-bar",
        "listed": False,
    }]


def test_guarantee_references_query_listed(asset_runner):
    run = asset_runner("sql/rules.sql")
    result = run("guarantee_references", [{}, {
        "nodes": nodes(
            ("comp-foo", "Foo", "draft", "component", None),
            ("comp-bar", "Bar", "draft", "component", None),
            ("G-BAR-001", None, None, "guarantee", "comp-bar"),
        ),
        "edges": edges(
            ("comp-foo", "comp-bar", "depends_on"),
            ("comp-foo", "G-BAR-001", "depends_on_guarantees"),
        ),
    }])
    assert result == [{
        "source_id": "comp-foo",
        "target_id": "G-BAR-001",
        "guarantee_id": "G-BAR-001",
        "owner_component_id": "comp-bar",
        "listed": True,
    }]