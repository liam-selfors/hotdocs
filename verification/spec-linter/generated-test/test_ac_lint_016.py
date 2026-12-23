# hotdocs-criterion: sha256:9579e74393814ce46c8b57a550fba45c8e0a45b7b3606f85716685a64e24d06c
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


def _with_frontmatter(rel):
    return FRONTMATTER + CLEAN_CORPUS[rel]


def _lint016(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-016"]


def _norm(path):
    return str(path).replace("\\", "/")


def test_requirement_with_frontmatter_fails_r_lint_016(tmp_path):
    write_corpus(tmp_path, {REQ_PATH: _with_frontmatter(REQ_PATH)})

    report = spec_linter.lint(None, tmp_path)

    found = _lint016(report)
    assert found, "expected an R-LINT-016 finding"
    fails = [f for f in found if field(f, "severity") == "fail"]
    assert fails, "R-LINT-016 finding must have fail severity"
    assert any(_norm(field(f, "file")).endswith(REQ_PATH) for f in fails)
    assert field(report, "hard_failures") >= 1


def test_clean_corpus_has_no_r_lint_016(tmp_path):
    write_corpus(tmp_path)

    report = spec_linter.lint(None, tmp_path)

    assert _lint016(report) == []


@pytest.mark.parametrize("rel", [
    'specs/components/foo/interface/library.md',
    'specs/components/foo/acceptance/AC-FOO-001.md',
    'specs/components/foo/constraints.md',
])
def test_other_unit_files_with_frontmatter_fail(tmp_path, rel):
    write_corpus(tmp_path, {rel: _with_frontmatter(rel)})

    report = spec_linter.lint(None, tmp_path)

    fails = [f for f in _lint016(report) if field(f, "severity") == "fail"]
    assert any(_norm(field(f, "file")).endswith(rel) for f in fails)


def test_interface_data_file_with_frontmatter_fails(tmp_path):
    rel = 'specs/components/foo/interface/data/Foo.md'
    text = FRONTMATTER + '# Foo\n\n```\nFoo: str\n```\n'
    write_corpus(tmp_path, {rel: text})

    report = spec_linter.lint(None, tmp_path)

    fails = [f for f in _lint016(report) if field(f, "severity") == "fail"]
    assert any(_norm(field(f, "file")).endswith(rel) for f in fails)


def test_component_md_frontmatter_not_flagged(tmp_path):
    write_corpus(tmp_path, {REQ_PATH: _with_frontmatter(REQ_PATH)})

    report = spec_linter.lint(None, tmp_path)

    for f in _lint016(report):
        assert not _norm(field(f, "file")).endswith(
            'specs/components/foo/component.md')
        assert not _norm(field(f, "file")).endswith('specs/product/foo.md')


def test_cli_json_reports_r_lint_016_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, {REQ_PATH: _with_frontmatter(REQ_PATH)})

    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])

    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    fails = [f for f in doc["findings"]
             if f["rule_id"] == "R-LINT-016" and f["severity"] == "fail"]
    assert any(_norm(f["file"]).endswith(REQ_PATH) for f in fails)
    assert doc["summary"]["hard_failures"] >= 1