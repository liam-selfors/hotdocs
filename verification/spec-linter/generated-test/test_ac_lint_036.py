# hotdocs-criterion: sha256:ebeaacd3073fd823cc179b21e25b88e608824932d82d7f762cdce59885854620
"""AC-LINT-036 (covers R-LINT-014): a glossary split recorded by an
architecture-level bounded-context decision, or a single glossary, gives
no R-LINT-014 finding."""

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
    '# Billing glossary\n'
    '\n'
    '- **Invoice** — a bill sent to a customer.\n'
)


def architecture_doc(phrase):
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
        'Billing and the core pipeline share no vocabulary, so the glossary\n'
        'is split along a ' + phrase + ' line into `specs/glossary.md` and\n'
        '`specs/glossary-billing.md`.\n'
    )


def lint_014_findings(repo_root):
    report = spec_linter.lint(None, repo_root)
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-014"]


def test_split_with_bounded_context_architecture_file_has_no_finding(tmp_path):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
        'specs/architecture/glossary-split.md': architecture_doc('bounded context'),
    })
    assert lint_014_findings(tmp_path) == []


def test_split_with_hyphenated_mixed_case_bounded_context_has_no_finding(tmp_path):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
        'specs/architecture/glossary-split.md': architecture_doc('Bounded-Context'),
    })
    assert lint_014_findings(tmp_path) == []


def test_single_glossary_without_architecture_file_has_no_finding(tmp_path):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
    })
    assert not (tmp_path / 'specs' / 'architecture').exists()
    assert lint_014_findings(tmp_path) == []


def test_control_split_without_architecture_file_is_flagged(tmp_path):
    # Control (R-LINT-014): the same split with no bounded-context
    # architecture file fails, once, for the extra glossary only.
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
    })
    findings = lint_014_findings(tmp_path)
    assert len(findings) == 1
    assert field(findings[0], "severity") == "fail"
    assert field(findings[0], "file") == "specs/glossary-billing.md"