# hotdocs-criterion: sha256:6cb77d883d43699b53d6c74981f09a373adefa49dd18031e2e01111328cfbef4
"""AC-LINT-019: a spec line ending in two trailing spaces is a fail-severity
R-LINT-019 finding naming that line."""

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


def _norm(path):
    return str(path).replace("\\", "/")


def _with_trailing_spaces(rel, line_no):
    """Return `rel`'s clean text with line `line_no` (1-based) ending in two spaces."""
    lines = CLEAN_CORPUS[rel].split("\n")
    assert not lines[line_no - 1].endswith((" ", "\t"))
    lines[line_no - 1] = lines[line_no - 1] + "  "
    return "\n".join(lines)


def _r019(report):
    return [f for f in field(report, "findings") if field(f, "rule_id") == "R-LINT-019"]


CASES = [
    # (file, 1-based line number) — a body line and a frontmatter line.
    ("specs/components/foo/constraints.md", 3),
    ("specs/components/foo/component.md", 3),
]


def test_clean_corpus_has_no_trailing_whitespace_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert _r019(report) == []
    assert field(report, "hard_failures") == 0


@pytest.mark.parametrize("rel,line_no", CASES)
def test_trailing_spaces_reported_as_fail_naming_line(tmp_path, rel, line_no):
    write_corpus(tmp_path, {rel: _with_trailing_spaces(rel, line_no)})

    report = spec_linter.lint(None, tmp_path)
    found = _r019(report)

    assert len(found) == 1, found
    finding = found[0]
    assert field(finding, "severity") == "fail"
    assert _norm(field(finding, "file")) == rel
    assert field(finding, "line") == line_no
    assert field(report, "hard_failures") >= 1


@pytest.mark.parametrize("rel,line_no", CASES)
def test_cli_exits_1_and_reports_finding(tmp_path, capsys, rel, line_no):
    write_corpus(tmp_path, {rel: _with_trailing_spaces(rel, line_no)})

    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out

    assert code == 1
    doc = json.loads(out)
    found = [f for f in doc["findings"] if f["rule_id"] == "R-LINT-019"]
    assert len(found) == 1, found
    assert found[0]["severity"] == "fail"
    assert _norm(found[0]["file"]) == rel
    assert found[0]["line"] == line_no