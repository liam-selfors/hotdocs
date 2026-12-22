# hotdocs-criterion: sha256:076ad60423965595d1719e60efc66834e6da3c21c14927b9626887cb27ac442f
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


REQ_FILE = "specs/components/foo/requirements/R-FOO-001.md"


def _uncovered_corpus(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_corpus(
        repo_root,
        {"specs/components/foo/acceptance/AC-FOO-001.md": None},
    )
    return repo_root


def _lint008(findings):
    return [f for f in findings if field(f, "rule_id") == "R-LINT-008"]


def test_clean_corpus_has_no_forward_traceability_finding(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_corpus(repo_root)
    report = spec_linter.lint(None, repo_root)
    assert _lint008(field(report, "findings")) == []


def test_uncovered_requirement_is_a_fail_finding_naming_it(tmp_path):
    repo_root = _uncovered_corpus(tmp_path)
    report = spec_linter.lint(None, repo_root)
    findings = _lint008(field(report, "findings"))
    naming = [f for f in findings if "R-FOO-001" in field(f, "message")]
    assert naming, findings
    assert any(field(f, "severity") == "fail" for f in naming)
    fail = [f for f in naming if field(f, "severity") == "fail"][0]
    assert field(fail, "file") == REQ_FILE
    assert field(fail, "line") == 1
    assert report.hard_failures >= 1


def test_cli_json_report_contains_fail_finding_and_exits_1(tmp_path, capsys):
    repo_root = _uncovered_corpus(tmp_path)
    code = spec_linter.main(["--format=json", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out)
    findings = [
        f for f in data["findings"]
        if f["rule_id"] == "R-LINT-008"
        and f["severity"] == "fail"
        and "R-FOO-001" in f["message"]
    ]
    assert findings, data
    assert findings[0]["file"] == REQ_FILE
    assert findings[0]["line"] == 1
    assert data["summary"]["hard_failures"] >= 1