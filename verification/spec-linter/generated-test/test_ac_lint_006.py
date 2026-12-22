# hotdocs-criterion: sha256:2f0eac65e82ae0fdedbd7aa1ab1cd53559ec299900e6980972e17a213a146308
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


COMPONENT_PATH = 'specs/components/foo/component.md'
CLEAN_FRONTMATTER = (
    'realizes: [P-FOO]\n'
    'sealed: false\n'
)


def component_with(frontmatter_tail):
    original = CLEAN_CORPUS[COMPONENT_PATH]
    assert CLEAN_FRONTMATTER in original
    return original.replace(CLEAN_FRONTMATTER, frontmatter_tail)


VARIANTS = {
    # sealed: false, realizes an empty list
    "sealed-false-empty-realizes": component_with(
        'realizes: []\n'
        'sealed: false\n'
    ),
    # sealed: false, no realizes key at all
    "sealed-false-no-realizes": component_with(
        'sealed: false\n'
    ),
    # sealed absent, realizes an empty list
    "sealed-absent-empty-realizes": component_with(
        'realizes: []\n'
    ),
    # sealed absent, no realizes key at all
    "sealed-absent-no-realizes": component_with(''),
}


def r006_fails(report):
    return [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-006"
        and field(f, "severity") == "fail"
    ]


def test_clean_corpus_has_no_r_lint_006_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-006"
    ] == []


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_unsealed_component_with_zero_realizes_fails_r_lint_006(tmp_path, variant):
    write_corpus(tmp_path, {COMPONENT_PATH: VARIANTS[variant]})

    report = spec_linter.lint(None, tmp_path)

    found = r006_fails(report)
    assert len(found) >= 1, field(report, "findings")
    assert any(field(f, "file") == COMPONENT_PATH for f in found), found
    assert field(report, "hard_failures") >= 1


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_cli_json_report_contains_r_lint_006_fail(tmp_path, variant, capsys):
    write_corpus(tmp_path, {COMPONENT_PATH: VARIANTS[variant]})

    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])

    out = capsys.readouterr().out
    doc = json.loads(out)
    found = [
        f for f in doc["findings"]
        if f["rule_id"] == "R-LINT-006" and f["severity"] == "fail"
    ]
    assert len(found) >= 1, doc
    assert any(f["file"] == COMPONENT_PATH for f in found), found
    assert doc["summary"]["hard_failures"] >= 1
    assert code == 1