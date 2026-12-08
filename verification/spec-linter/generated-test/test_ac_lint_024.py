# hotdocs-criterion: sha256:0cb60a8c9d1eb30e63a6873858eceddea1b7e08b45a715224092c6d9cdbd9dec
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


COMPONENT = 'specs/components/foo/component.md'
CITATION_SENTENCE = 'Makes a foo, extracted once D30 found a real coupling.\n'

PURPOSE_CITING = CLEAN_CORPUS[COMPONENT].replace(
    '## Purpose\n\nMakes a foo.\n',
    '## Purpose\n\n' + CITATION_SENTENCE,
)

RATIONALE_CITING = CLEAN_CORPUS[COMPONENT].replace(
    '## Purpose\n\nMakes a foo.\n',
    '## Purpose\n\nMakes a foo.\n\n## Rationale\n\n'
    + 'Extracted once D30 found a real coupling.\n',
)


def lint024(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-024"]


def test_purpose_decision_citation_fails_rationale_does_not(tmp_path):
    assert PURPOSE_CITING != CLEAN_CORPUS[COMPONENT]
    assert RATIONALE_CITING != CLEAN_CORPUS[COMPONENT]

    # First component: decision citation inside Purpose -> R-LINT-024 fail.
    bad_root = tmp_path / "bad"
    bad_root.mkdir()
    write_corpus(bad_root, {COMPONENT: PURPOSE_CITING})

    bad_report = spec_linter.lint(None, bad_root)
    bad = lint024(bad_report)
    assert len(bad) >= 1, field(bad_report, "findings")
    for finding in bad:
        assert field(finding, "severity") == "fail"
        assert field(finding, "file") == COMPONENT
    assert field(bad_report, "hard_failures") >= 1

    exit_code = spec_linter.main(["--repo-root=" + str(bad_root)])
    assert exit_code == 1

    # Second component: Purpose has no citation; same citation moved to Rationale.
    good_root = tmp_path / "good"
    good_root.mkdir()
    write_corpus(good_root, {COMPONENT: RATIONALE_CITING})

    good_report = spec_linter.lint(None, good_root)
    assert lint024(good_report) == [], field(good_report, "findings")