# hotdocs-criterion: sha256:56f447b50e04bf3db757cc53fbb95085f4b35bfb698e3adc23fecf311e608df7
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BAR_COMPONENT = (
    '---\n'
    'id: comp-bar\n'
    'title: Bar\n'
    'status: draft\n'
    'owners: [team-a]\n'
    'depends_on: []\n'
    'sealed: true\n'
    'source_path: legacy/bar/\n'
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
)

BAR_FILES = {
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


def foo_component(depends_on):
    original = CLEAN_CORPUS['specs/components/foo/component.md']
    assert 'depends_on: []\n' in original
    return original.replace(
        'depends_on: []\n',
        'depends_on: ' + depends_on + '\n'
        'depends_on_guarantees: [G-BAR-001]\n',
    )


def build(repo_root, depends_on):
    changes = dict(BAR_FILES)
    changes['specs/components/foo/component.md'] = foo_component(depends_on)
    write_corpus(repo_root, changes)


def lint018(findings):
    return [f for f in findings if field(f, "rule_id") == "R-LINT-018"]


def test_missing_owning_dependency_is_fail_naming_comp_bar(tmp_path):
    build(tmp_path, '[]')
    report = spec_linter.lint(None, tmp_path)
    found = lint018(field(report, "findings"))
    matching = [
        f for f in found
        if field(f, "severity") == "fail" and "comp-bar" in field(f, "message")
    ]
    assert matching, [
        (field(f, "rule_id"), field(f, "severity"), field(f, "message"))
        for f in field(report, "findings")
    ]
    assert field(report, "hard_failures") >= 1


def test_listed_owning_dependency_gives_no_lint_018(tmp_path):
    build(tmp_path, '[comp-bar]')
    report = spec_linter.lint(None, tmp_path)
    assert lint018(field(report, "findings")) == []


def test_cli_json_reports_finding_and_exits_1(tmp_path, capsys):
    build(tmp_path, '[]')
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    matching = [
        f for f in doc["findings"]
        if f["rule_id"] == "R-LINT-018"
        and f["severity"] == "fail"
        and "comp-bar" in f["message"]
    ]
    assert matching
    assert doc["summary"]["hard_failures"] >= 1