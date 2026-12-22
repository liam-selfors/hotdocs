# hotdocs-criterion: sha256:7193cf22b606b2f4c20b8a5e942fe100a705c26bf1986e09d9290ee3091500ac
"""AC-LINT-033: lint includes citation-checker's and size-checker's findings
as Findings, and load_corpus is corpus-loader's function."""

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


COMPONENT_MD = 'specs/components/foo/component.md'


def _purpose_160_words():
    words = ['Makes', 'a', 'foo.'] + ['item'] * 157
    assert len(words) == 160
    return ' '.join(words)


def _broken_component_md():
    text = CLEAN_CORPUS[COMPONENT_MD]
    # A Purpose section of 160 words (no decision citation in it).
    text = text.replace(
        '## Purpose\n\nMakes a foo.\n',
        '## Purpose\n\n' + _purpose_160_words() + '\n',
    )
    # A citation of a decision that has no decision file, in the Change log.
    text = text.replace(
        '- Initial draft.\n',
        '- Initial draft, per D9999.\n',
    )
    assert _purpose_160_words() in text
    assert 'D9999' in text
    return text


def _build(repo_root):
    write_corpus(repo_root, {COMPONENT_MD: _broken_component_md()})


def _is_finding(value):
    if isinstance(value, dict):
        return False
    finding_cls = getattr(spec_linter, 'Finding', None)
    if finding_cls is not None and isinstance(finding_cls, type):
        return isinstance(value, finding_cls)
    return type(value).__name__ == 'Finding'


def test_lint_includes_citation_and_size_findings_as_findings(tmp_path):
    _build(tmp_path)

    report = spec_linter.lint(None, tmp_path)

    findings = list(field(report, 'findings'))

    cite = [f for f in findings if field(f, 'rule_id') == 'R-CITE-001']
    size = [f for f in findings if field(f, 'rule_id') == 'R-SIZE-004']

    assert len(cite) == 1, findings
    assert len(size) == 1, findings

    for f in (cite[0], size[0]):
        assert _is_finding(f), repr(f)
        assert field(f, 'severity') == 'fail'
        assert str(field(f, 'file')).replace('\\', '/') == COMPONENT_MD

    assert field(report, 'hard_failures') == 2, findings


def test_load_corpus_returns_corpus_with_component(tmp_path):
    _build(tmp_path)

    corpus = spec_linter.load_corpus(tmp_path)

    assert type(corpus).__name__ == 'Corpus'
    components = field(corpus, 'components')
    assert 'foo' in components