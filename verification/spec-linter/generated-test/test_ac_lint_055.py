# hotdocs-criterion: sha256:b837d445509fa8fa1b41a091454eb8a1fbec9bbf75a6473446e577c1bceb4d6c
"""AC-LINT-055 (covers R-LINT-007): every .md file directly in a component's
requirements/ directory, whatever its name (only README.md skipped), is
checked; other file types and files in subdirectories are ignored."""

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


REQ_DIR = "specs/components/foo/requirements/"
NOTES_TEXT = "# Notes\n\nThese are some loose notes about the foo component.\n"


def _describe(findings):
    return [
        (field(f, "rule_id"), field(f, "severity"), field(f, "file"), field(f, "message"))
        for f in findings
    ]


def test_clean_corpus_has_no_findings(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, "findings"))
    assert findings == [], _describe(findings)


def test_oddly_named_requirement_file_is_checked(tmp_path):
    rel = REQ_DIR + "zz-R-FOO-001.md"
    write_corpus(tmp_path, {rel: CLEAN_CORPUS[REQ_DIR + "R-FOO-001.md"]})
    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, "findings"))
    matching = [
        f for f in findings
        if field(f, "rule_id") == "R-LINT-007"
        and field(f, "severity") == "fail"
        and field(f, "file") == rel
    ]
    assert matching, _describe(findings)
    assert field(report, "hard_failures") >= 1


def test_readme_in_requirements_is_not_a_requirement(tmp_path):
    write_corpus(tmp_path, {REQ_DIR + "README.md": NOTES_TEXT})
    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, "findings"))
    assert findings == [], _describe(findings)
    assert field(report, "hard_failures") == 0
    assert field(report, "warnings") == 0


def test_other_types_and_subdirectories_are_ignored(tmp_path):
    write_corpus(
        tmp_path,
        {
            REQ_DIR + "notes.txt": NOTES_TEXT,
            REQ_DIR + "old/R-FOO-009.md": NOTES_TEXT,
        },
    )
    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, "findings"))
    lint007 = [f for f in findings if field(f, "rule_id") == "R-LINT-007"]
    assert lint007 == [], _describe(lint007)