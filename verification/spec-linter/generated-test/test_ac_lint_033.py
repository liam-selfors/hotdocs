# hotdocs-criterion: sha256:bc08eb10146879f59b3caac08ce2a735b6432713dcacc88c19fca104a4b5bccd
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


COMPONENT_MD = 'specs/components/foo/component.md'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def build_corpus(repo_root):
    purpose = ' '.join(['word'] * 160) + '\n'
    assert len(purpose.split()) == 160
    text = CLEAN_CORPUS[COMPONENT_MD]
    assert 'Makes a foo.\n' in text
    text = text.replace('Makes a foo.\n', purpose)
    old_scope = '**Out of scope:** everything else.\n'
    assert old_scope in text
    text = text.replace(old_scope, '**Out of scope:** everything else (`D999`).\n')
    write_corpus(repo_root, {COMPONENT_MD: text})


def _is_finding(f):
    if isinstance(f, dict):
        return False
    if type(f).__name__ != 'Finding':
        return False
    finding_cls = getattr(spec_linter, 'Finding', None)
    if isinstance(finding_cls, type):
        return isinstance(f, finding_cls)
    return True


def test_lint_includes_citation_and_size_findings(tmp_path):
    build_corpus(tmp_path)

    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, 'findings'))

    cite = [i for i, f in enumerate(findings)
            if field(f, 'rule_id') == 'R-CITE-001']
    size = [i for i, f in enumerate(findings)
            if field(f, 'rule_id') == 'R-SIZE-004']

    assert len(cite) == 1, findings
    assert len(size) == 1, findings

    for idx in (cite[0], size[0]):
        f = findings[idx]
        assert _is_finding(f), f
        assert field(f, 'severity') == 'fail'
        assert field(f, 'file') == COMPONENT_MD

    # citation-checker's findings come before size-checker's
    assert cite[0] < size[0]

    assert field(report, 'hard_failures') == 2


def test_load_corpus_is_exposed_and_loads_component(tmp_path):
    build_corpus(tmp_path)

    load_corpus = spec_linter.load_corpus
    corpus = load_corpus(tmp_path)

    assert type(corpus).__name__ == 'Corpus'
    components = field(corpus, 'components')
    assert 'foo' in components