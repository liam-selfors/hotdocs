# hotdocs-criterion: sha256:f9f6dd81a33b1a40670bed6b61ecb3e9d7800918b5737de2850aa8bb25db18b0
"""AC-LINT-004: a depends_on cycle (A -> B, B -> A) yields a fail-severity
R-LINT-004 finding naming both components."""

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


def _foo_component(depends_on):
    return CLEAN_CORPUS['specs/components/foo/component.md'].replace(
        'depends_on: []\n', 'depends_on: ' + depends_on + '\n'
    )


def _bar_files(depends_on):
    """A second component mirroring comp-foo, with the given depends_on list."""
    component = (
        CLEAN_CORPUS['specs/components/foo/component.md']
        .replace('id: comp-foo\n', 'id: comp-bar\n')
        .replace('title: Foo\n', 'title: Bar\n')
        .replace('# Foo\n', '# Bar\n')
        .replace('Makes a foo.\n', 'Makes a bar.\n')
        .replace('making a foo.', 'making a bar.')
        .replace('depends_on: []\n', 'depends_on: ' + depends_on + '\n')
    )
    return {
        'specs/components/bar/component.md': component,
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
        'specs/components/bar/constraints.md': (
            '# Bar — Non-Functional Constraints\n'
            '\n'
            '- **Pure.** No I/O.\n'
        ),
    }


def _cycle_findings(report):
    return [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-004"
    ]


def test_two_component_cycle_reports_fail_naming_both(tmp_path):
    changes = {'specs/components/foo/component.md': _foo_component('[comp-bar]')}
    changes.update(_bar_files('[comp-foo]'))
    write_corpus(tmp_path, changes)

    report = spec_linter.lint(None, tmp_path)

    matching = [
        f for f in _cycle_findings(report)
        if field(f, "severity") == "fail"
        and "comp-foo" in field(f, "message")
        and "comp-bar" in field(f, "message")
    ]
    assert matching, (
        "expected a fail R-LINT-004 finding naming comp-foo and comp-bar; got "
        + repr([(field(f, "rule_id"), field(f, "severity"), field(f, "message"))
                for f in field(report, "findings")])
    )
    assert field(report, "hard_failures") >= 1


def test_acyclic_dependency_reports_no_cycle_finding(tmp_path):
    changes = {'specs/components/foo/component.md': _foo_component('[comp-bar]')}
    changes.update(_bar_files('[]'))
    write_corpus(tmp_path, changes)

    report = spec_linter.lint(None, tmp_path)

    assert _cycle_findings(report) == []