# hotdocs-criterion: sha256:77e76ce1d2bd320f724bc4f5752fafcf8fb51225978dcb9dcef3548340f5ebae
"""AC-LINT-036 (covers R-LINT-014).

Given specs/glossary.md and specs/glossary-billing.md, and a file under
specs/architecture/ whose body records a bounded-context split of the
glossary, lint(None, repo_root) reports no R-LINT-014 finding.

Given only specs/glossary.md and no such architecture file,
lint(None, repo_root) reports no R-LINT-014 finding.
"""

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
    'Canonical vocabulary.\n'
    '\n'
    '- **Foo** — a thing that make_foo returns.\n'
)

GLOSSARY_BILLING = (
    '# Billing glossary\n'
    '\n'
    '- **Invoice** — a request for payment.\n'
)


def architecture_doc(body_line):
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
        + body_line + '\n'
    )


def lint_014_findings(repo_root):
    report = spec_linter.lint(None, repo_root)
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-014"]


@pytest.mark.parametrize("body_line", [
    "Billing and core form two bounded contexts: the bounded context "
    "split gives billing its own glossary.",
    "Billing is a separate Bounded-Context from the core, so its "
    "vocabulary lives in its own glossary file.",
    "The two subsystems are split along a BOUNDED CONTEXT line.",
])
def test_two_glossaries_with_bounded_context_split_have_no_finding(tmp_path, body_line):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
        'specs/architecture/glossary-split.md': architecture_doc(body_line),
    })
    assert lint_014_findings(tmp_path) == []


def test_only_main_glossary_without_architecture_file_has_no_finding(tmp_path):
    write_corpus(tmp_path, {'specs/glossary.md': GLOSSARY})
    assert not (tmp_path / 'specs' / 'architecture').exists()
    assert lint_014_findings(tmp_path) == []


def test_control_two_glossaries_without_split_decision_are_reported(tmp_path):
    # Control: the same two glossaries with no bounded-context decision do
    # trigger R-LINT-014, so the passing cases above are due to the split
    # decision and not to the rule never running.
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
    })
    findings = lint_014_findings(tmp_path)
    assert len(findings) == 1
    assert str(field(findings[0], "file")).replace("\\", "/").endswith(
        "specs/glossary-billing.md")
    assert field(findings[0], "severity") == "fail"


def test_control_architecture_file_without_phrase_does_not_count(tmp_path):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        'specs/glossary-billing.md': GLOSSARY_BILLING,
        'specs/architecture/glossary-split.md': architecture_doc(
            "Billing keeps its own vocabulary file for convenience."),
    })
    findings = lint_014_findings(tmp_path)
    assert len(findings) == 1
    assert str(field(findings[0], "file")).replace("\\", "/").endswith(
        "specs/glossary-billing.md")