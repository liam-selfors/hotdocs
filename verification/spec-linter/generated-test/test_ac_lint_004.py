# hotdocs-criterion: sha256:d357758ae1470921f1d2eacdd9c782c1ccc4005d31ba161cbc834f48fb001f90
"""AC-LINT-004: a depends_on cycle (A -> B -> A) yields a fail-severity
R-LINT-004 finding naming both components by their comp-<slug> ids."""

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


def _cycle_changes():
    foo_root = CLEAN_CORPUS['specs/components/foo/component.md']
    foo_cyclic = foo_root.replace('depends_on: []\n', 'depends_on: [comp-bar]\n')
    bar_root = (
        foo_root
        .replace('id: comp-foo\n', 'id: comp-bar\n')
        .replace('title: Foo\n', 'title: Bar\n')
        .replace('depends_on: []\n', 'depends_on: [comp-foo]\n')
        .replace('# Foo\n', '# Bar\n')
        .replace('Makes a foo.', 'Makes a bar.')
        .replace('making a foo.', 'making a bar.')
    )
    assert 'depends_on: [comp-bar]\n' in foo_cyclic
    assert 'id: comp-bar\n' in bar_root
    assert 'depends_on: [comp-foo]\n' in bar_root
    return {
        'specs/components/foo/component.md': foo_cyclic,
        'specs/components/bar/component.md': bar_root,
        'specs/components/bar/requirements/R-BAR-001.md': (
            '# R-BAR-001\n'
            '\n'
            '**R-BAR-001** — `make_bar()` MUST return the string `"bar"`.\n'
        ),
        'specs/components/bar/interface/library.md': (
            '# Library\n'
            '\n'
            'One module file, `bar.py`.\n'
            '\n'
            '```\n'
            'make_bar() -> str\n'
            '```\n'
        ),
        'specs/components/bar/acceptance/AC-BAR-001.md': (
            '# AC-BAR-001\n'
            '\n'
            'Covers: R-BAR-001\n'
            'Kind: generated-test\n'
            '\n'
            '```gherkin\n'
            'Given nothing\n'
            'When make_bar() is called\n'
            'Then the result is "bar"\n'
            '```\n'
        ),
        'specs/components/bar/constraints.md': (
            '# Bar — Non-Functional Constraints\n'
            '\n'
            '- **Pure.** No I/O.\n'
        ),
    }


def _cycle_findings(findings):
    out = []
    for f in findings:
        if field(f, "rule_id") != "R-LINT-004":
            continue
        if field(f, "severity") != "fail":
            continue
        message = field(f, "message")
        if "comp-foo" in message and "comp-bar" in message:
            out.append(f)
    return out


def test_clean_corpus_has_no_cycle_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    rules = [field(f, "rule_id") for f in field(report, "findings")]
    assert "R-LINT-004" not in rules


def test_lint_reports_cycle_naming_both_components(tmp_path):
    write_corpus(tmp_path, _cycle_changes())
    report = spec_linter.lint(None, tmp_path)
    findings = field(report, "findings")
    matching = _cycle_findings(findings)
    assert matching, (
        "expected a fail R-LINT-004 finding naming comp-foo and comp-bar, got: "
        + repr([(field(f, "rule_id"), field(f, "severity"), field(f, "message"))
                for f in findings])
    )
    assert field(report, "hard_failures") >= 1


def test_cli_json_reports_cycle_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, _cycle_changes())
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    doc = json.loads(out)
    matching = _cycle_findings(doc["findings"])
    assert matching, "no fail R-LINT-004 finding naming both components: " + out
    assert doc["summary"]["hard_failures"] >= 1
    assert code == 1