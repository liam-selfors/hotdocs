# hotdocs-criterion: sha256:76423764076a6d3daea98933f3f1acf0e2b701e284452f630a0c5bab392c5089
"""AC-LINT-005: a component with sealed: true and no source_path fails R-LINT-005."""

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


COMPONENT = 'specs/components/foo/component.md'

SEALED_NO_SOURCE = CLEAN_CORPUS[COMPONENT].replace(
    'sealed: false\n', 'sealed: true\n'
)


def _lint005(findings):
    return [f for f in findings if field(f, "rule_id") == "R-LINT-005"]


def test_clean_corpus_has_no_r_lint_005(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert _lint005(field(report, "findings")) == []


def test_sealed_without_source_path_fails_r_lint_005(tmp_path):
    assert 'sealed: true\n' in SEALED_NO_SOURCE
    assert 'source_path' not in SEALED_NO_SOURCE
    write_corpus(tmp_path, {COMPONENT: SEALED_NO_SOURCE})

    report = spec_linter.lint(None, tmp_path)
    findings = _lint005(field(report, "findings"))
    fails = [f for f in findings if field(f, "severity") == "fail"]
    assert fails, "expected a fail-severity R-LINT-005 finding, got %r" % (
        field(report, "findings"),
    )
    assert any(
        str(field(f, "file")).replace("\\", "/").endswith(COMPONENT)
        for f in fails
    )
    assert field(report, "hard_failures") >= 1

    as_json = report.to_json()
    assert isinstance(as_json, dict)
    assert any(
        f["rule_id"] == "R-LINT-005" and f["severity"] == "fail"
        for f in as_json["findings"]
    )


def test_cli_reports_r_lint_005_and_exits_1(tmp_path):
    write_corpus(tmp_path, {COMPONENT: SEALED_NO_SOURCE})

    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])

    assert code == 1
    doc = json.loads(out.getvalue())
    assert any(
        f["rule_id"] == "R-LINT-005" and f["severity"] == "fail"
        for f in doc["findings"]
    )
    assert doc["summary"]["hard_failures"] >= 1