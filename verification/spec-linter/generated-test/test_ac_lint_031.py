# hotdocs-criterion: sha256:657f494558212c8e613d78e314538cd29a6668aa15e691658972d982bfca48ec
"""AC-LINT-031: only components whose interface/cli.md lacks a citing,
covered requirement get an R-LINT-031 warning."""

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


def cli_md(name):
    return (
        '# CLI\n'
        '\n'
        '```\n'
        + name + ' run [--verbose]\n'
        '```\n'
        '\n'
        'Exit code `0` on success.\n'
    )


def component_md(slug, title):
    text = CLEAN_CORPUS['specs/components/foo/component.md']
    text = text.replace('id: comp-foo\n', 'id: comp-' + slug + '\n')
    text = text.replace('title: Foo\n', 'title: ' + title + '\n')
    text = text.replace('# Foo\n', '# ' + title + '\n')
    return text


def requirement(rid, sentence):
    return '# ' + rid + '\n\n**' + rid + '** — ' + sentence + '\n'


def acceptance(acid, covers):
    return (
        '# ' + acid + '\n'
        '\n'
        'Covers: ' + covers + '\n'
        'Kind: generated-test\n'
        '\n'
        '```gherkin\n'
        'Given nothing\n'
        'When the command runs\n'
        'Then it exits 0\n'
        '```\n'
    )


def constraints(title):
    return '# ' + title + ' — Non-Functional Constraints\n\n- **Pure.** No I/O.\n'


def build(repo_root):
    changes = {
        # First component: foo — cli.md, a citing requirement, and a criterion covering it.
        'specs/components/foo/interface/cli.md': cli_md('foo'),
        'specs/components/foo/requirements/R-FOO-002.md': requirement(
            'R-FOO-002',
            'The command in `interface/cli.md` MUST exit `0` when it succeeds.',
        ),
        'specs/components/foo/acceptance/AC-FOO-002.md': acceptance('AC-FOO-002', 'R-FOO-002'),

        # Second component: bar — cli.md and a citing requirement, but no criterion covers it.
        'specs/components/bar/component.md': component_md('bar', 'Bar'),
        'specs/components/bar/interface/cli.md': cli_md('bar'),
        'specs/components/bar/requirements/R-BAR-001.md': requirement(
            'R-BAR-001',
            '`make_bar()` MUST return the string `"bar"`.',
        ),
        'specs/components/bar/acceptance/AC-BAR-001.md': acceptance('AC-BAR-001', 'R-BAR-001'),
        'specs/components/bar/requirements/R-BAR-002.md': requirement(
            'R-BAR-002',
            'The command in `interface/cli.md` MUST exit `0` when it succeeds.',
        ),
        'specs/components/bar/constraints.md': constraints('Bar'),

        # Third component: baz — cli.md, but no requirement cites it.
        'specs/components/baz/component.md': component_md('baz', 'Baz'),
        'specs/components/baz/interface/cli.md': cli_md('baz'),
        'specs/components/baz/requirements/R-BAZ-001.md': requirement(
            'R-BAZ-001',
            '`make_baz()` MUST return the string `"baz"`.',
        ),
        'specs/components/baz/acceptance/AC-BAZ-001.md': acceptance('AC-BAZ-001', 'R-BAZ-001'),
        'specs/components/baz/constraints.md': constraints('Baz'),
    }
    write_corpus(repo_root, changes)


def belongs_to(finding, slug):
    file = str(field(finding, 'file') or '').replace('\\', '/')
    message = str(field(finding, 'message') or '')
    return ('specs/components/' + slug + '/') in file or ('comp-' + slug) in message


def test_ac_lint_031_only_uncited_or_uncovered_cli_components_warn(tmp_path):
    repo_root = tmp_path / 'repo'
    repo_root.mkdir()
    build(repo_root)

    report = spec_linter.lint(None, repo_root)
    findings = [f for f in field(report, 'findings') if field(f, 'rule_id') == 'R-LINT-031']

    foo = [f for f in findings if belongs_to(f, 'foo')]
    bar = [f for f in findings if belongs_to(f, 'bar')]
    baz = [f for f in findings if belongs_to(f, 'baz')]

    assert foo == [], 'covered, cited CLI component must not get R-LINT-031: ' + repr(foo)
    assert len(bar) == 1, 'uncovered citing requirement must get one R-LINT-031: ' + repr(findings)
    assert len(baz) == 1, 'no citing requirement must get one R-LINT-031: ' + repr(findings)

    # Only the second and third components are flagged.
    assert len(findings) == 2, repr(findings)

    for f in bar + baz:
        assert field(f, 'severity') == 'warn', repr(f)