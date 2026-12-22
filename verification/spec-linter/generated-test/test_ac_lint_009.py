# hotdocs-criterion: sha256:641f9a2efaa88baf1770bf782d74fa6c53bbae0c52b27e3aab6c001f0b48418f
"""AC-LINT-009: a Covers: tag naming a nonexistent id is a fail-severity
finding for rule R-LINT-009 (backward traceability)."""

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


DANGLING_AC = (
    '# AC-FOO-002\n'
    '\n'
    'Covers: R-DOES-NOT-EXIST\n'
    'Kind: generated-test\n'
    '\n'
    '```gherkin\n'
    'Given nothing\n'
    'When make_foo() is called twice\n'
    'Then both results are "foo"\n'
    '```\n'
)

DANGLING_CHANGES = {
    'specs/components/foo/acceptance/AC-FOO-002.md': DANGLING_AC,
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _lint_009_fails(findings):
    return [
        f for f in findings
        if field(f, "rule_id") == "R-LINT-009"
        and field(f, "severity") == "fail"
    ]


def test_clean_corpus_has_no_r_lint_009_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, "findings"))
    assert not [f for f in findings if field(f, "rule_id") == "R-LINT-009"]


def test_dangling_covers_is_fail_finding_for_r_lint_009(tmp_path):
    write_corpus(tmp_path, DANGLING_CHANGES)
    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, "findings"))
    matches = _lint_009_fails(findings)
    assert matches, findings
    assert field(report, "hard_failures") >= 1


def test_dangling_covers_in_json_report(tmp_path):
    write_corpus(tmp_path, DANGLING_CHANGES)
    report = spec_linter.lint(None, tmp_path)
    data = report.to_json()
    assert isinstance(data, dict)
    matches = [
        f for f in data["findings"]
        if f["rule_id"] == "R-LINT-009" and f["severity"] == "fail"
    ]
    assert matches, data
    assert data["summary"]["hard_failures"] >= 1


def test_cli_reports_r_lint_009_fail_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, DANGLING_CHANGES)
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out)
    matches = [
        f for f in data["findings"]
        if f["rule_id"] == "R-LINT-009" and f["severity"] == "fail"
    ]
    assert matches, data