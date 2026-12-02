# hotdocs-criterion: sha256:6c6900f24a1f4c7290a93b0e7c530d42fe3d3aadcd70b5686007e0635aed54e8
"""AC-LINT-017: a guarantee file whose heading disagrees with its filename
stem is a fail-severity finding for R-LINT-017."""

import io
import json
import contextlib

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


GUARANTEE_PATH = 'specs/components/foo/interface/guarantees/G-FOO-001.md'


def guarantee_text(heading_id):
    return (
        '# ' + heading_id + '\n'
        '\n'
        '**' + heading_id + '** — `make_foo()` MUST return the same value '
        'on every call.\n'
    )


def lint017_findings(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-017"]


def test_mismatched_guarantee_heading_is_fail_finding(tmp_path):
    write_corpus(tmp_path, {GUARANTEE_PATH: guarantee_text('G-FOO-002')})

    report = spec_linter.lint(None, tmp_path)

    found = lint017_findings(report)
    assert any(field(f, "severity") == "fail" for f in found), (
        "expected a fail-severity R-LINT-017 finding, got: "
        + repr(field(report, "findings"))
    )
    assert field(report, "hard_failures") >= 1


def test_matching_guarantee_heading_has_no_lint017_finding(tmp_path):
    write_corpus(tmp_path, {GUARANTEE_PATH: guarantee_text('G-FOO-001')})

    report = spec_linter.lint(None, tmp_path)

    assert lint017_findings(report) == []


def test_cli_reports_lint017_and_exits_1(tmp_path):
    write_corpus(tmp_path, {GUARANTEE_PATH: guarantee_text('G-FOO-002')})

    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = spec_linter.main(
            ["--format=json", "--repo-root=" + str(tmp_path)])

    assert code == 1
    doc = json.loads(out.getvalue())
    assert any(f["rule_id"] == "R-LINT-017" and f["severity"] == "fail"
               for f in doc["findings"])