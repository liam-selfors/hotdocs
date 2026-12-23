# hotdocs-criterion: sha256:f3ca96b0dfa29d5da1e7576dec2e321b7dbb46eae57e7cee705d606e11c40629
"""AC-LINT-007: a requirement with no RFC 2119 keyword fails lint under R-LINT-007."""

import io
import json
from contextlib import redirect_stdout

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

# Same requirement bullet, with no RFC 2119 keyword in any case.
NO_KEYWORD_REQUIREMENT = (
    '# R-FOO-001\n'
    '\n'
    '**R-FOO-001** — `make_foo()` returns the string `"foo"`.\n'
)


def _r007_fails(report):
    return [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-007" and field(f, "severity") == "fail"
    ]


def test_clean_corpus_has_no_r_lint_007_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert not [
        f for f in field(report, "findings") if field(f, "rule_id") == "R-LINT-007"
    ]
    assert field(report, "hard_failures") == 0


def test_requirement_without_rfc2119_keyword_fails_r_lint_007(tmp_path):
    write_corpus(tmp_path, {REQ_PATH: NO_KEYWORD_REQUIREMENT})
    report = spec_linter.lint(None, tmp_path)

    fails = _r007_fails(report)
    assert fails, "expected a fail-severity R-LINT-007 finding, got: " + repr(
        [(field(f, "rule_id"), field(f, "severity"), field(f, "file"))
         for f in field(report, "findings")]
    )
    assert any(
        str(field(f, "file")).replace("\\", "/").endswith(REQ_PATH) for f in fails
    )
    assert field(report, "hard_failures") >= 1


def test_requirement_without_keyword_json_report_and_exit_code(tmp_path):
    write_corpus(tmp_path, {REQ_PATH: NO_KEYWORD_REQUIREMENT})

    report = spec_linter.lint(None, tmp_path)
    data = report.to_json()
    assert isinstance(data, dict)
    assert any(
        f["rule_id"] == "R-LINT-007" and f["severity"] == "fail"
        for f in data["findings"]
    )
    assert data["summary"]["hard_failures"] >= 1

    buf = io.StringIO()
    with redirect_stdout(buf):
        code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    assert code == 1
    printed = json.loads(buf.getvalue())
    assert any(
        f["rule_id"] == "R-LINT-007" and f["severity"] == "fail"
        for f in printed["findings"]
    )