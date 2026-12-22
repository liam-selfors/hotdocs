# hotdocs-criterion: sha256:078e2fb1ba2e8b4e72079c7c83045e1883ed927361f174c914162fb2bdf900de
"""AC-LINT-052: context_interfaces items must be transitive, not direct, dependencies (R-LINT-040)."""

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


TOP_FILE = 'specs/components/top/component.md'
# Frontmatter lines: 1 '---', 2 id, 3 title, 4 status, 5 owners,
# 6 depends_on, 7 context_interfaces (when present).
CONTEXT_LINE_NO = 7


def component_files(slug, depends_on, context_line=None):
    upper = slug.upper()
    title = slug.capitalize()
    fm = (
        '---\n'
        'id: comp-' + slug + '\n'
        'title: ' + title + '\n'
        'status: draft\n'
        'owners: [team-a]\n'
        'depends_on: [' + ', '.join(depends_on) + ']\n'
    )
    if context_line is not None:
        fm += context_line + '\n'
    fm += (
        'realizes: [P-FOO]\n'
        'sealed: false\n'
        '---\n'
    )
    body = (
        '\n'
        '# ' + title + '\n'
        '\n'
        '## Purpose\n'
        '\n'
        'Makes a ' + slug + '.\n'
        '\n'
        '## Scope\n'
        '\n'
        '**In scope:** making a ' + slug + '. **Out of scope:** everything else.\n'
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
    base = 'specs/components/' + slug + '/'
    rid = 'R-' + upper + '-001'
    acid = 'AC-' + upper + '-001'
    func = 'make_' + slug + '()'
    return {
        base + 'component.md': fm + body,
        base + 'requirements/' + rid + '.md': (
            '# ' + rid + '\n'
            '\n'
            '**' + rid + '** — `' + func + '` MUST return the string `"' + slug + '"`.\n'
        ),
        base + 'interface/library.md': (
            '# Library\n'
            '\n'
            'One module file, `' + slug + '.py`.\n'
            '\n'
            '```\n'
            'make_' + slug + '() -> str\n'
            '```\n'
        ),
        base + 'acceptance/' + acid + '.md': (
            '# ' + acid + '\n'
            '\n'
            'Covers: ' + rid + '\n'
            'Kind: generated-test\n'
            '\n'
            '```gherkin\n'
            'Given nothing\n'
            'When ' + func + ' is called\n'
            'Then the result is "' + slug + '"\n'
            '```\n'
        ),
        base + 'constraints.md': (
            '# ' + title + ' — Non-Functional Constraints\n'
            '\n'
            '- **Pure.** No I/O.\n'
        ),
    }


def build(repo_root, context_line):
    changes = {}
    changes.update(component_files('low', []))
    changes.update(component_files('mid', ['comp-low']))
    changes.update(component_files('other', []))
    changes.update(component_files('top', ['comp-mid'], context_line))
    write_corpus(repo_root, changes)


def r040(report):
    return [f for f in field(report, 'findings') if field(f, 'rule_id') == 'R-LINT-040']


def norm(path):
    return str(path).replace('\\', '/')


def test_fixture_without_context_interfaces_is_clean(tmp_path):
    build(tmp_path, None)
    report = spec_linter.lint(None, tmp_path)
    assert field(report, 'hard_failures') == 0, [
        (field(f, 'rule_id'), field(f, 'message')) for f in field(report, 'findings')
    ]
    assert r040(report) == []


def test_transitive_dependency_gives_no_finding(tmp_path):
    build(tmp_path, 'context_interfaces: [comp-low]')
    report = spec_linter.lint(None, tmp_path)
    assert r040(report) == []
    assert field(report, 'hard_failures') == 0, [
        (field(f, 'rule_id'), field(f, 'message')) for f in field(report, 'findings')
    ]


def test_non_dependency_and_direct_dependency_each_reported_once(tmp_path):
    build(tmp_path, 'context_interfaces: [comp-other, comp-mid]')
    report = spec_linter.lint(None, tmp_path)
    found = r040(report)
    assert len(found) == 2, [(field(f, 'file'), field(f, 'message')) for f in found]
    for f in found:
        assert norm(field(f, 'file')) == TOP_FILE
        assert field(f, 'severity') == 'fail'
        assert field(f, 'line') == CONTEXT_LINE_NO
    assert sorted(field(f, 'message') for f in found) == sorted([
        "context interface 'comp-other' is not a transitive dependency",
        "context interface 'comp-mid' is already a direct dependency",
    ])
    assert field(report, 'hard_failures') == 2