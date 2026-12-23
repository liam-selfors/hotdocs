# hotdocs-criterion: sha256:88688c7b4e35e8bc0d36ce8326a90226010014eddeef9a4afcbb28b9965b062a
"""AC-LINT-018b: a depends_on_guarantees entry that resolves to no
existing G-<comp>-NNN id is a fail-severity R-LINT-018 finding."""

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


def _bad_component_text():
    original = CLEAN_CORPUS[COMPONENT]
    marker = 'realizes: [P-FOO]\n'
    assert marker in original
    return original.replace(
        marker, marker + 'depends_on_guarantees: [G-DOES-NOT-EXIST]\n', 1
    )


def _write_bad_corpus(repo_root):
    write_corpus(repo_root, {COMPONENT: _bad_component_text()})


def test_clean_corpus_has_no_r_lint_018_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert not [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-018"
    ]


def test_unresolvable_guarantee_gives_fail_finding_for_r_lint_018(tmp_path):
    _write_bad_corpus(tmp_path)

    report = spec_linter.lint(None, tmp_path)
    findings = field(report, "findings")

    r018 = [f for f in findings if field(f, "rule_id") == "R-LINT-018"]
    assert r018, "expected an R-LINT-018 finding, got: " + repr(
        [(field(f, "rule_id"), field(f, "severity"), field(f, "message"))
         for f in findings]
    )
    assert any(field(f, "severity") == "fail" for f in r018), repr(
        [(field(f, "severity"), field(f, "message")) for f in r018]
    )
    assert field(report, "hard_failures") >= 1


def test_unresolvable_guarantee_in_json_report_and_exit_code(tmp_path):
    _write_bad_corpus(tmp_path)

    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = spec_linter.main(
            ["--format=json", "--repo-root=" + str(tmp_path)]
        )

    assert code == 1, (out.getvalue(), err.getvalue())
    doc = json.loads(out.getvalue())
    r018 = [f for f in doc["findings"] if f["rule_id"] == "R-LINT-018"]
    assert any(f["severity"] == "fail" for f in r018), doc
    assert doc["summary"]["hard_failures"] >= 1