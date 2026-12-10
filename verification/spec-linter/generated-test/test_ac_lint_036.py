# hotdocs-criterion: sha256:90b83b2efd050833f891ceb563b65c03c609a839e5ea7938a7091696f39d45b2
"""AC-LINT-036: a bounded-context split decision, or a single glossary,
gives no R-LINT-014 finding (covers R-LINT-014)."""

import pytest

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


GLOSSARY = (
    '# Glossary\n'
    '\n'
    '- **Foo** — a thing that is made.\n'
)

GLOSSARY_BILLING = (
    '# Billing Glossary\n'
    '\n'
    '- **Invoice** — a bill sent to a customer.\n'
)


def architecture_split(phrase):
    return (
        '---\n'
        'id: arch-glossary-split\n'
        'title: Glossary Split\n'
        'status: draft\n'
        'owners: [team-a]\n'
        'depends_on: []\n'
        '---\n'
        '\n'
        '# Glossary Split\n'
        '\n'
        'Billing and core share no vocabulary, so the glossary is split\n'
        'along a ' + phrase + ' line into `specs/glossary.md` and\n'
        '`specs/glossary-billing.md`.\n'
    )


def lint_014(repo_root):
    report = spec_linter.lint(None, repo_root)
    findings = field(report, "findings")
    return [f for f in findings if field(f, "rule_id") == "R-LINT-014"]


@pytest.mark.parametrize("phrase", ["bounded-context", "Bounded Context", "BOUNDED-CONTEXT"])
def test_split_glossary_with_bounded_context_decision_has_no_finding(tmp_path, phrase):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
        'specs/architecture/glossary-split.md': architecture_split(phrase),
    })
    assert lint_014(tmp_path) == []


def test_single_glossary_without_architecture_file_has_no_finding(tmp_path):
    write_corpus(tmp_path, {'specs/glossary.md': GLOSSARY})
    assert not (tmp_path / 'specs' / 'architecture').exists()
    assert lint_014(tmp_path) == []


def test_control_split_glossary_without_decision_is_flagged(tmp_path):
    # Control for the two scenarios above (R-LINT-014): the same split with
    # no bounded-context decision gives one finding, for the extra file only.
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
    })
    found = lint_014(tmp_path)
    assert len(found) == 1
    assert field(found[0], "file") == 'specs/glossary-billing.md'
    assert field(found[0], "severity") == 'fail'


def test_control_architecture_file_without_phrase_does_not_count(tmp_path):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
        'specs/architecture/glossary-split.md': architecture_split('subsystem'),
    })
    found = lint_014(tmp_path)
    assert len(found) == 1
    assert field(found[0], "file") == 'specs/glossary-billing.md'