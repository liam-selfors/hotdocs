# hotdocs-criterion: sha256:b28be7734baafb8eee4ba29889cd28e67388a13ca49fe58b4945921d16d81285
"""AC-LINT-016: a unit file carrying a YAML frontmatter block fails lint (R-LINT-016)."""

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


REQ_PATH = 'specs/components/foo/requirements/R-FOO-001.md'

FRONTMATTER = (
    '---\n'
    'id: R-FOO-001\n'
    'title: Foo returns foo\n'
    'status: draft\n'
    '---\n'
    '\n'
)


def _norm(p):
    return str(p).replace("\\", "/")


def _lint016_fails(report):
    return [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-016" and field(f, "severity") == "fail"
    ]


def test_clean_corpus_has_no_r_lint_016_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-016"
    ] == []


def test_requirement_with_frontmatter_fails_r_lint_016(tmp_path):
    write_corpus(tmp_path, {REQ_PATH: FRONTMATTER + CLEAN_CORPUS[REQ_PATH]})
    report = spec_linter.lint(None, tmp_path)

    hits = _lint016_fails(report)
    assert hits, "expected a fail-severity R-LINT-016 finding, got: %r" % (
        [(field(f, "rule_id"), field(f, "severity"), field(f, "file"))
         for f in field(report, "findings")],
    )
    assert any(_norm(field(f, "file")).endswith(REQ_PATH) for f in hits)
    assert field(report, "hard_failures") >= 1


def test_requirement_with_frontmatter_fails_via_cli(tmp_path, capsys):
    write_corpus(tmp_path, {REQ_PATH: FRONTMATTER + CLEAN_CORPUS[REQ_PATH]})
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out)
    hits = [
        f for f in data["findings"]
        if f["rule_id"] == "R-LINT-016" and f["severity"] == "fail"
    ]
    assert any(_norm(f["file"]).endswith(REQ_PATH) for f in hits)
    assert data["summary"]["hard_failures"] >= 1


@pytest.mark.parametrize("rel", [
    'specs/components/foo/interface/library.md',
    'specs/components/foo/acceptance/AC-FOO-001.md',
    'specs/components/foo/constraints.md',
])
def test_other_unit_files_with_frontmatter_fail_r_lint_016(tmp_path, rel):
    write_corpus(tmp_path, {rel: FRONTMATTER + CLEAN_CORPUS[rel]})
    report = spec_linter.lint(None, tmp_path)
    hits = _lint016_fails(report)
    assert any(_norm(field(f, "file")).endswith(rel) for f in hits)