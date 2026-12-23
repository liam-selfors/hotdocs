# hotdocs-criterion: sha256:6b1d061aeecb5755ab7cac06cc7cc2bb14dea46b8b7944d98fccf21c7f69e8f7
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

# 160 words in one paragraph, no decision citations.
PURPOSE_160 = ' '.join(['word'] * 159 + ['end.'])
assert len(PURPOSE_160.split()) == 160


def build(repo_root):
    text = CLEAN_CORPUS[COMPONENT_MD]
    text = text.replace('Makes a foo.\n', PURPOSE_160 + '\n', 1)
    # Cite a decision number with no decision file, outside Purpose.
    text = text.replace('- Initial draft.\n', '- Initial draft (`D9999`).\n', 1)
    assert PURPOSE_160 in text and '`D9999`' in text
    write_corpus(repo_root, {COMPONENT_MD: text})


def norm(path):
    return str(path).replace('\\', '/')


def test_lint_includes_citation_and_size_findings(tmp_path):
    build(tmp_path)
    assert not (tmp_path / 'specs' / 'decisions' / 'D9999.md').exists()

    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, 'findings'))

    for f in findings:
        assert not isinstance(f, dict), f
        assert type(f).__name__ == 'Finding'
    finding_cls = getattr(spec_linter, 'Finding', None)
    if finding_cls is not None:
        for f in findings:
            assert isinstance(f, finding_cls)

    cite = [
        (i, f) for i, f in enumerate(findings)
        if field(f, 'rule_id') == 'R-CITE-001'
        and field(f, 'severity') == 'fail'
        and norm(field(f, 'file')) == COMPONENT_MD
    ]
    size = [
        (i, f) for i, f in enumerate(findings)
        if field(f, 'rule_id') == 'R-SIZE-004'
        and field(f, 'severity') == 'fail'
        and norm(field(f, 'file')) == COMPONENT_MD
    ]
    assert len(cite) == 1, findings
    assert len(size) == 1, findings

    # citation-checker's findings come before size-checker's.
    assert cite[0][0] < size[0][0]

    fails = [f for f in findings if field(f, 'severity') == 'fail']
    assert len(fails) == 2, fails
    assert field(report, 'hard_failures') == 2


def test_load_corpus_returns_corpus_with_component(tmp_path):
    build(tmp_path)
    load_corpus = spec_linter.load_corpus
    assert callable(load_corpus)

    corpus = load_corpus(tmp_path)
    assert type(corpus).__name__ == 'Corpus'
    components = field(corpus, 'components')
    assert 'foo' in components
    comp = components['foo']
    assert type(comp).__name__ == 'Component'
    root = field(comp, 'root')
    assert root is not None
    assert field(root, 'rel_path') == COMPONENT_MD
    assert field(root, 'doc_id') == 'comp-foo'