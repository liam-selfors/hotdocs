# hotdocs-criterion: sha256:d30d1620091240bf49023fd1587ff092a50c88a25ba84daaa0180349f8190ddc
"""AC-LINT-024: a component's Purpose section must not cite a decision id.

Covers: R-LINT-024
"""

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


COMPONENT = 'specs/components/foo/component.md'
ORIGINAL_PURPOSE = '## Purpose\n\nMakes a foo.\n\n'
CITATION_SENTENCE = 'extracted once D30 found a real coupling'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def lint024(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-024"]


def component_with_purpose(purpose_text):
    original = CLEAN_CORPUS[COMPONENT]
    assert ORIGINAL_PURPOSE in original
    return original.replace(
        ORIGINAL_PURPOSE,
        '## Purpose\n\n' + purpose_text + '\n\n',
    )


def component_with_rationale(rationale_text):
    original = CLEAN_CORPUS[COMPONENT]
    assert ORIGINAL_PURPOSE in original
    return original.replace(
        ORIGINAL_PURPOSE,
        ORIGINAL_PURPOSE + '## Rationale\n\n' + rationale_text + '\n\n',
    )


def test_clean_corpus_has_no_r_lint_024(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert lint024(report) == []


def test_purpose_citing_bare_decision_fails_r_lint_024(tmp_path):
    text = component_with_purpose(
        'Makes a foo, ' + CITATION_SENTENCE + '.')
    assert CITATION_SENTENCE in text
    write_corpus(tmp_path, {COMPONENT: text})

    report = spec_linter.lint(None, tmp_path)
    found = lint024(report)

    assert len(found) >= 1
    for f in found:
        assert field(f, "severity") == "fail"
        assert field(f, "file") == COMPONENT
    assert field(report, "hard_failures") >= 1


def test_purpose_citing_decision_fails_via_cli_exit_code(tmp_path):
    text = component_with_purpose(
        'Makes a foo, ' + CITATION_SENTENCE + '.')
    write_corpus(tmp_path, {COMPONENT: text})

    code = spec_linter.main(['--repo-root=' + str(tmp_path)])
    assert code == 1


def test_purpose_citing_backtick_decision_fails_r_lint_024(tmp_path):
    text = component_with_purpose(
        'Makes a foo, extracted once `D30` found a real coupling.')
    write_corpus(tmp_path, {COMPONENT: text})

    report = spec_linter.lint(None, tmp_path)
    found = lint024(report)

    assert len(found) >= 1
    for f in found:
        assert field(f, "severity") == "fail"
        assert field(f, "file") == COMPONENT


def test_citation_moved_to_rationale_gives_no_r_lint_024(tmp_path):
    text = component_with_rationale(
        'Extracted once D30 found a real coupling.')
    assert '## Rationale' in text
    assert 'D30' in text
    purpose_part = text.split('## Purpose', 1)[1].split('## Rationale', 1)[0]
    assert 'D30' not in purpose_part
    write_corpus(tmp_path, {COMPONENT: text})

    report = spec_linter.lint(None, tmp_path)
    assert lint024(report) == []


def test_both_components_side_by_side(tmp_path):
    bad_root = tmp_path / "bad"
    good_root = tmp_path / "good"
    bad_root.mkdir()
    good_root.mkdir()

    write_corpus(bad_root, {COMPONENT: component_with_purpose(
        'Makes a foo, ' + CITATION_SENTENCE + '.')})
    write_corpus(good_root, {COMPONENT: component_with_rationale(
        'Extracted once D30 found a real coupling.')})

    bad = spec_linter.lint(None, bad_root)
    good = spec_linter.lint(None, good_root)

    bad_found = lint024(bad)
    assert len(bad_found) >= 1
    assert all(field(f, "severity") == "fail" for f in bad_found)
    assert lint024(good) == []