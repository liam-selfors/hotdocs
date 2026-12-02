# hotdocs-criterion: sha256:6c16b2934239570cbce2c637cb18795118febd5b977a480a9e49bd1d8db5279c
"""AC-LINT-019: a line ending in two trailing spaces yields a fail-severity
R-LINT-019 finding naming that line."""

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


def _norm(path):
    return str(path).replace("\\", "/")


def _r019(report):
    return [f for f in field(report, "findings") if field(f, "rule_id") == "R-LINT-019"]


REQ_PATH = 'specs/components/foo/requirements/R-FOO-001.md'
COMP_PATH = 'specs/components/foo/component.md'


def test_clean_corpus_has_no_trailing_whitespace_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert _r019(report) == []


@pytest.mark.parametrize(
    "rel, new_text, expected_line",
    [
        (
            REQ_PATH,
            CLEAN_CORPUS[REQ_PATH].replace(
                '`"foo"`.\n', '`"foo"`.  \n'
            ),
            3,
        ),
        (
            COMP_PATH,
            CLEAN_CORPUS[COMP_PATH].replace(
                'Makes a foo.\n', 'Makes a foo.  \n'
            ),
            15,
        ),
    ],
    ids=["requirement-file", "component-root"],
)
def test_two_trailing_spaces_reported_as_fail(tmp_path, rel, new_text, expected_line):
    # Sanity: exactly one line of the changed file ends in trailing whitespace,
    # and it is the expected one.
    lines = new_text.splitlines()
    trailing = [i + 1 for i, ln in enumerate(lines) if ln != ln.rstrip()]
    assert trailing == [expected_line]
    assert lines[expected_line - 1].endswith("  ")

    write_corpus(tmp_path, {rel: new_text})
    report = spec_linter.lint(None, tmp_path)

    found = _r019(report)
    assert len(found) == 1, found
    finding = found[0]
    assert field(finding, "severity") == "fail"
    assert _norm(field(finding, "file")) == rel
    assert field(finding, "line") == expected_line
    assert field(report, "hard_failures") >= 1