# hotdocs-criterion: sha256:3f2fc0ce3ca646221f8e1eab2e36ca11612b82dece5151302f8822d9c02fe082
from pathlib import Path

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
    'Canonical vocabulary.\n'
    '\n'
    '- **Foo** — a thing that is made.\n'
)

GLOSSARY_BILLING = (
    '# Billing Glossary\n'
    '\n'
    'Vocabulary of the billing subsystem.\n'
    '\n'
    '- **Invoice** — a request for payment.\n'
)


def split_doc(phrase):
    return (
        '---\n'
        'id: arch-glossary-split\n'
        'title: Glossary Split\n'
        'status: draft\n'
        'owners: [team-a]\n'
        '---\n'
        '\n'
        '# Glossary Split\n'
        '\n'
        '## Purpose\n'
        '\n'
        'Billing and the core spec pipeline share no vocabulary, so the\n'
        'glossary is split along a ' + phrase + ' line: billing terms live\n'
        'in `specs/glossary-billing.md`, everything else in\n'
        '`specs/glossary.md`.\n'
    )


def r014_findings(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-014"]


def test_two_glossaries_with_bounded_context_split_has_no_r_lint_014(tmp_path):
    repo_root = Path(tmp_path)
    write_corpus(repo_root, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
        'specs/architecture/glossary-split.md': split_doc('bounded context'),
    })
    report = spec_linter.lint(None, repo_root)
    assert r014_findings(report) == []


def test_bounded_context_match_is_case_insensitive_and_hyphenated(tmp_path):
    repo_root = Path(tmp_path)
    write_corpus(repo_root, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
        'specs/architecture/glossary-split.md': split_doc('Bounded-Context'),
    })
    report = spec_linter.lint(None, repo_root)
    assert r014_findings(report) == []


def test_single_glossary_without_architecture_file_has_no_r_lint_014(tmp_path):
    repo_root = Path(tmp_path)
    write_corpus(repo_root, {'specs/glossary.md': GLOSSARY})
    assert not (repo_root / 'specs' / 'architecture').exists()
    report = spec_linter.lint(None, repo_root)
    assert r014_findings(report) == []


def test_two_glossaries_without_split_decision_do_get_r_lint_014(tmp_path):
    # Contrast case from R-LINT-014: without the architecture decision, the
    # extra glossary file is flagged, so the two clean cases above are
    # meaningful rather than vacuous.
    repo_root = Path(tmp_path)
    write_corpus(repo_root, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
    })
    report = spec_linter.lint(None, repo_root)
    found = r014_findings(report)
    assert len(found) == 1
    assert field(found[0], "severity") == "fail"