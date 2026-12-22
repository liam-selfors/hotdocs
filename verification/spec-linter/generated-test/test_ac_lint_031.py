# hotdocs-criterion: sha256:b61d637b9a182f486b60b626ae0435504aeda700ec21ebc340525f373a606397
"""AC-LINT-031: a component with interface/cli.md gets an R-LINT-031 warn
unless one of its requirements cites interface/cli.md and a criterion
covers that requirement."""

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


def cli_doc(slug):
    return (
        '# CLI\n'
        '\n'
        '```\n'
        'hotdocs ' + slug + ' [--format=json|text]\n'
        '```\n'
    )


def clone_component(slug, Name):
    """Copy foo's component files under a new slug, renamed throughout."""
    def rename(text):
        return (text.replace('comp-foo', 'comp-' + slug)
                    .replace('R-FOO-', 'R-' + slug.upper() + '-')
                    .replace('AC-FOO-', 'AC-' + slug.upper() + '-')
                    .replace('Foo', Name)
                    .replace('foo', slug))

    changes = {}
    for rel in (
        'specs/components/foo/component.md',
        'specs/components/foo/requirements/R-FOO-001.md',
        'specs/components/foo/interface/library.md',
        'specs/components/foo/acceptance/AC-FOO-001.md',
        'specs/components/foo/constraints.md',
    ):
        new_rel = (rel.replace('components/foo/', 'components/' + slug + '/')
                      .replace('R-FOO-', 'R-' + slug.upper() + '-')
                      .replace('AC-FOO-', 'AC-' + slug.upper() + '-'))
        changes[new_rel] = rename(CLEAN_CORPUS[rel])
    return changes


def citing_requirement(req_id):
    return (
        '# ' + req_id + '\n'
        '\n'
        '**' + req_id + '** — The CLI in `interface/cli.md` MUST accept '
        '`--format=json` and `--format json`, and MUST exit `2` on an '
        'unknown argument.\n'
    )


def covering_criterion(ac_id, req_id):
    return (
        '# ' + ac_id + '\n'
        '\n'
        'Covers: ' + req_id + '\n'
        'Kind: generated-test\n'
        '\n'
        '```gherkin\n'
        'Given nothing\n'
        'When the CLI is run with an unknown argument\n'
        'Then it exits 2\n'
        '```\n'
    )


def build(repo_root):
    changes = {}
    # First: cli.md, a citing requirement, and a criterion covering it.
    changes['specs/components/foo/interface/cli.md'] = cli_doc('foo')
    changes['specs/components/foo/requirements/R-FOO-002.md'] = (
        citing_requirement('R-FOO-002'))
    changes['specs/components/foo/acceptance/AC-FOO-002.md'] = (
        covering_criterion('AC-FOO-002', 'R-FOO-002'))

    # Second: cli.md and a citing requirement no criterion covers.
    changes.update(clone_component('bar', 'Bar'))
    changes['specs/components/bar/interface/cli.md'] = cli_doc('bar')
    changes['specs/components/bar/requirements/R-BAR-002.md'] = (
        citing_requirement('R-BAR-002'))

    # Third: cli.md and no requirement citing it.
    changes.update(clone_component('baz', 'Baz'))
    changes['specs/components/baz/interface/cli.md'] = cli_doc('baz')

    write_corpus(repo_root, changes)


def lint_031(repo_root):
    report = spec_linter.lint(None, repo_root)
    return [f for f in field(report, 'findings')
            if field(f, 'rule_id') == 'R-LINT-031']


def test_baseline_clean_corpus_has_no_r_lint_031(tmp_path):
    write_corpus(tmp_path)
    assert lint_031(tmp_path) == []


def test_only_uncovered_and_uncited_components_warn(tmp_path):
    build(tmp_path)
    findings = lint_031(tmp_path)

    assert len(findings) == 2, [field(f, 'message') for f in findings]

    for f in findings:
        assert field(f, 'severity') == 'warn'

    messages = [field(f, 'message') for f in findings]
    assert not any('comp-foo' in m for m in messages), messages

    named = []
    for m in messages:
        hits = [c for c in ('comp-bar', 'comp-baz') if c in m]
        assert len(hits) == 1, m
        named.append(hits[0])
    assert sorted(named) == ['comp-bar', 'comp-baz']


def test_r_lint_031_findings_never_fail(tmp_path):
    build(tmp_path)
    findings = lint_031(tmp_path)
    assert findings
    assert all(field(f, 'severity') != 'fail' for f in findings)