# hotdocs-criterion: sha256:634090290c7284d29a29f9d475f1abe5c4e4fe073de3bb2a2b3768f7930779d2
import json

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
COMP_PATH = 'specs/components/foo/component.md'


def _req_with_trailing_spaces():
    return (
        '# R-FOO-001\n'
        '\n'
        '**R-FOO-001** — `make_foo()` MUST return the string `"foo"`.  \n'
    )


def _comp_with_trailing_spaces_in_frontmatter():
    text = CLEAN_CORPUS[COMP_PATH]
    # line 3 is "title: Foo"
    return text.replace('title: Foo\n', 'title: Foo  \n', 1)


def _lint019(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-019"]


def test_clean_corpus_has_no_trailing_whitespace_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert _lint019(report) == []


def test_trailing_spaces_in_body_line_is_fail_finding_naming_that_line(tmp_path):
    write_corpus(tmp_path, {REQ_PATH: _req_with_trailing_spaces()})
    report = spec_linter.lint(None, tmp_path)
    found = _lint019(report)
    assert len(found) == 1
    f = found[0]
    assert field(f, "severity") == "fail"
    assert field(f, "file") == REQ_PATH
    assert field(f, "line") == 3
    assert field(report, "hard_failures") >= 1


def test_trailing_spaces_in_frontmatter_line_is_fail_finding(tmp_path):
    write_corpus(tmp_path, {COMP_PATH: _comp_with_trailing_spaces_in_frontmatter()})
    report = spec_linter.lint(None, tmp_path)
    found = _lint019(report)
    assert len(found) == 1
    f = found[0]
    assert field(f, "severity") == "fail"
    assert field(f, "file") == COMP_PATH
    assert field(f, "line") == 3


def test_strict_off_still_fails(tmp_path):
    write_corpus(tmp_path, {REQ_PATH: _req_with_trailing_spaces()})
    report = spec_linter.lint(None, tmp_path, strict=False)
    found = _lint019(report)
    assert [field(f, "severity") for f in found] == ["fail"]


def test_cli_json_reports_finding_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, {REQ_PATH: _req_with_trailing_spaces()})
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    found = [f for f in doc["findings"] if f["rule_id"] == "R-LINT-019"]
    assert len(found) == 1
    assert found[0]["severity"] == "fail"
    assert found[0]["file"] == REQ_PATH
    assert found[0]["line"] == 3
    assert doc["summary"]["hard_failures"] >= 1


def test_cli_text_names_that_line(tmp_path, capsys):
    write_corpus(tmp_path, {REQ_PATH: _req_with_trailing_spaces()})
    code = spec_linter.main(["--repo-root", str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    lines = [l for l in out.splitlines()
             if l.startswith(REQ_PATH + ":3: fail R-LINT-019:")]
    assert len(lines) == 1