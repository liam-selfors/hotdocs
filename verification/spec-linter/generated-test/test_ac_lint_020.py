# hotdocs-criterion: sha256:f8730f4819923e21f35accecd3cd7b1ddbb795cc408a0f79d21d81f21de0ba9e
"""AC-LINT-020: a depends_on_guarantees entry whose guarantee's owning
component (taken from the guarantee file's path) is missing from the
component's depends_on fails with R-LINT-018."""

import io
import json
import contextlib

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


# comp-bar, built by mirroring comp-foo's clean files, plus one guarantee.
BAR_FILES = {
    'specs/components/bar/component.md': (
        CLEAN_CORPUS['specs/components/foo/component.md']
        .replace('id: comp-foo\n', 'id: comp-bar\n')
        .replace('title: Foo\n', 'title: Bar\n')
        .replace('# Foo\n', '# Bar\n')
        .replace('Makes a foo.', 'Makes a bar.')
        .replace('making a foo.', 'making a bar.')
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
        '**G-BAR-001** — `make_bar()` MUST return the same value on every call.\n'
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
    text = CLEAN_CORPUS['specs/components/foo/component.md']
    assert 'depends_on: []\n' in text
    return text.replace(
        'depends_on: []\n',
        'depends_on: ' + depends_on + '\n'
        'depends_on_guarantees: [G-BAR-001]\n',
    )


def r018_fails(report):
    return [
        f for f in field(report, 'findings')
        if field(f, 'rule_id') == 'R-LINT-018' and field(f, 'severity') == 'fail'
    ]


def test_control_listed_owner_has_no_r_lint_018(tmp_path):
    changes = dict(BAR_FILES)
    changes['specs/components/foo/component.md'] = foo_component('[comp-bar]')
    write_corpus(tmp_path, changes)

    report = spec_linter.lint(None, tmp_path)

    assert [
        f for f in field(report, 'findings')
        if field(f, 'rule_id') == 'R-LINT-018'
    ] == []


def test_guarantee_owner_not_in_depends_on_fails_r_lint_018(tmp_path):
    changes = dict(BAR_FILES)
    changes['specs/components/foo/component.md'] = foo_component('[]')
    write_corpus(tmp_path, changes)

    report = spec_linter.lint(None, tmp_path)

    fails = r018_fails(report)
    assert len(fails) >= 1, field(report, 'findings')
    assert field(report, 'hard_failures') >= 1


def test_cli_exits_1_and_reports_r_lint_018(tmp_path):
    changes = dict(BAR_FILES)
    changes['specs/components/foo/component.md'] = foo_component('[]')
    write_corpus(tmp_path, changes)

    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = spec_linter.main(['--format=json', '--repo-root=' + str(tmp_path)])

    assert code == 1
    doc = json.loads(out.getvalue())
    assert any(
        f['rule_id'] == 'R-LINT-018' and f['severity'] == 'fail'
        for f in doc['findings']
    ), doc
    assert doc['summary']['hard_failures'] >= 1