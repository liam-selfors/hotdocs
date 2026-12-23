# hotdocs-criterion: sha256:202a8e9c752265dc5e4c2b91bfafbe5a62f2719314a8aace693875579aa69ffa
"""AC-LINT-006: a non-sealed component with zero realizes entries fails R-LINT-006."""

import json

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


COMPONENT = 'specs/components/foo/component.md'
CLEAN_COMPONENT = CLEAN_CORPUS[COMPONENT]

# sealed: false, realizes present but empty
EMPTY_REALIZES = CLEAN_COMPONENT.replace('realizes: [P-FOO]\n', 'realizes: []\n')
# sealed: false, realizes key absent
ABSENT_REALIZES = CLEAN_COMPONENT.replace('realizes: [P-FOO]\n', '')
# sealed key absent, realizes key absent
ABSENT_BOTH = CLEAN_COMPONENT.replace('realizes: [P-FOO]\n', '').replace(
    'sealed: false\n', '')
# sealed key absent, realizes present but empty
SEALED_ABSENT_EMPTY = EMPTY_REALIZES.replace('sealed: false\n', '')

VARIANTS = {
    "sealed-false-empty-realizes": EMPTY_REALIZES,
    "sealed-false-no-realizes": ABSENT_REALIZES,
    "no-sealed-no-realizes": ABSENT_BOTH,
    "no-sealed-empty-realizes": SEALED_ABSENT_EMPTY,
}


def _lint006(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-006"]


def test_sanity_variants_differ_from_clean():
    for text in VARIANTS.values():
        assert text != CLEAN_COMPONENT
        assert "P-FOO" not in text.split("---\n")[1]


def test_clean_corpus_has_no_r_lint_006(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert _lint006(report) == []


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_zero_realizes_non_sealed_fails(tmp_path, name):
    write_corpus(tmp_path, {COMPONENT: VARIANTS[name]})
    report = spec_linter.lint(None, tmp_path)
    found = _lint006(report)
    fails = [f for f in found if field(f, "severity") == "fail"]
    assert fails, "expected a fail-severity R-LINT-006 finding, got %r" % (found,)
    assert any(str(field(f, "file")).replace("\\", "/").endswith(COMPONENT)
               for f in fails)
    assert field(report, "hard_failures") >= 1


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_zero_realizes_non_sealed_fails_in_json(tmp_path, name):
    write_corpus(tmp_path, {COMPONENT: VARIANTS[name]})
    report = spec_linter.lint(None, tmp_path)
    data = report.to_json()
    assert isinstance(data, dict)
    assert any(f["rule_id"] == "R-LINT-006" and f["severity"] == "fail"
               for f in data["findings"])
    assert data["summary"]["hard_failures"] >= 1


def test_cli_reports_r_lint_006_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, {COMPONENT: EMPTY_REALIZES})
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out)
    assert any(f["rule_id"] == "R-LINT-006" and f["severity"] == "fail"
               for f in data["findings"])