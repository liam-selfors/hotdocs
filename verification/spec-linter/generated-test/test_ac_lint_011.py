# hotdocs-criterion: sha256:a641f56f78f115382114db6c5f19a99eb270366563159bd6daee3a169d5c232d
"""AC-LINT-011: a Definitions entry that near-verbatim copies a glossary
definition (token-overlap ratio >= 0.8) is a fail-severity R-LINT-011 finding."""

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


GLOSSARY_DEFINITION = (
    'a small reusable unit of output that a foo produces once per '
    'request and caches for later reuse by its callers.'
)

# Near-verbatim: one extra word ("all") over the glossary's own text.
NEAR_COPY = (
    'a small reusable unit of output that a foo produces once per '
    'request and caches for later reuse by all its callers.'
)

UNRELATED = (
    'here, only the rendered banner image shown above every page.'
)

GLOSSARY = (
    '# Glossary\n'
    '\n'
    'Canonical vocabulary for this spec corpus.\n'
    '\n'
    '- **Widget** — ' + GLOSSARY_DEFINITION + '\n'
)


def component_with_definition(text):
    return CLEAN_CORPUS['specs/components/foo/component.md'].replace(
        'No deltas from `specs/glossary.md`.\n',
        '- **Widget** — ' + text + '\n',
    )


def lint_011_findings(repo_root):
    report = spec_linter.lint(None, repo_root)
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-011"]


def test_near_verbatim_definition_is_a_fail_finding(tmp_path):
    repo_root = Path(tmp_path)
    write_corpus(repo_root, {
        'specs/glossary.md': GLOSSARY,
        'specs/components/foo/component.md':
            component_with_definition(NEAR_COPY),
    })

    findings = lint_011_findings(repo_root)

    assert findings, "expected an R-LINT-011 finding"
    assert any(field(f, "severity") == "fail" for f in findings)
    fail = next(f for f in findings if field(f, "severity") == "fail")
    assert field(fail, "file") == "specs/components/foo/component.md"


def test_report_counts_the_failure(tmp_path):
    repo_root = Path(tmp_path)
    write_corpus(repo_root, {
        'specs/glossary.md': GLOSSARY,
        'specs/components/foo/component.md':
            component_with_definition(NEAR_COPY),
    })
    report = spec_linter.lint(None, repo_root)
    assert field(report, "hard_failures") >= 1


def test_no_finding_without_a_copied_definition(tmp_path):
    repo_root = Path(tmp_path)
    write_corpus(repo_root, {'specs/glossary.md': GLOSSARY})
    assert lint_011_findings(repo_root) == []


def test_dissimilar_definition_is_not_r_lint_011(tmp_path):
    repo_root = Path(tmp_path)
    write_corpus(repo_root, {
        'specs/glossary.md': GLOSSARY,
        'specs/components/foo/component.md':
            component_with_definition(UNRELATED),
    })
    assert [f for f in lint_011_findings(repo_root)
            if field(f, "severity") == "fail"] == []