# hotdocs-criterion: sha256:2e0ff999f3de0884cd846d37a1066bec22b107d0c7dc8d31a4033d2cba118df2
"""AC-LINT-024: a component's Purpose citing a decision id fails with R-LINT-024;
the same citation moved to the Rationale section produces no R-LINT-024 finding."""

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


COMPONENT_PATH = 'specs/components/foo/component.md'
CLEAN_PURPOSE = '## Purpose\n\nMakes a foo.\n\n'
CITATION = 'extracted once D30 found a real coupling'


def _component_with_purpose_citation(citation_text):
    text = CLEAN_CORPUS[COMPONENT_PATH]
    assert CLEAN_PURPOSE in text
    return text.replace(
        CLEAN_PURPOSE,
        '## Purpose\n\nMakes a foo, ' + citation_text + '.\n\n',
    )


def _component_with_rationale_citation(citation_text):
    text = CLEAN_CORPUS[COMPONENT_PATH]
    assert CLEAN_PURPOSE in text
    return text.replace(
        CLEAN_PURPOSE,
        CLEAN_PURPOSE
        + '## Rationale\n\nThis component was ' + citation_text + '.\n\n',
    )


def _lint024(report):
    return [f for f in field(report, 'findings')
            if field(f, 'rule_id') == 'R-LINT-024']


def test_purpose_with_decision_citation_fails_r_lint_024(tmp_path):
    repo_root = tmp_path / 'purpose'
    write_corpus(repo_root, {
        COMPONENT_PATH: _component_with_purpose_citation(CITATION),
    })

    report = spec_linter.lint(None, repo_root)
    found = _lint024(report)

    assert len(found) >= 1, field(report, 'findings')
    for f in found:
        assert field(f, 'severity') == 'fail'
        assert field(f, 'file').replace('\\', '/').endswith(COMPONENT_PATH)
    assert field(report, 'hard_failures') >= 1


def test_purpose_with_backticked_decision_citation_fails_r_lint_024(tmp_path):
    repo_root = tmp_path / 'purpose_bt'
    write_corpus(repo_root, {
        COMPONENT_PATH: _component_with_purpose_citation(
            'extracted once `D30` found a real coupling'),
    })

    report = spec_linter.lint(None, repo_root)
    found = _lint024(report)

    assert len(found) >= 1, field(report, 'findings')
    assert all(field(f, 'severity') == 'fail' for f in found)


def test_citation_moved_to_rationale_has_no_r_lint_024(tmp_path):
    repo_root = tmp_path / 'rationale'
    write_corpus(repo_root, {
        COMPONENT_PATH: _component_with_rationale_citation(CITATION),
    })

    report = spec_linter.lint(None, repo_root)

    assert _lint024(report) == [], field(report, 'findings')


def test_cli_exit_code_reflects_purpose_citation(tmp_path):
    repo_root = tmp_path / 'cli'
    write_corpus(repo_root, {
        COMPONENT_PATH: _component_with_purpose_citation(CITATION),
    })

    code = spec_linter.main(['--format=json', '--repo-root=' + str(repo_root)])

    assert code == 1