# hotdocs-criterion: sha256:8bdb3f497e9f8a265bef820119ee17de4d01262d2c85be21a0b34066b361bfc6
"""AC-LINT-008: a requirement with zero covering acceptance criteria is a
fail-severity finding for R-LINT-008 naming that requirement."""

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


# R-FOO-001 loses its only criterion; R-FOO-002 is added together with a
# criterion covering it, so it must not be reported.
UNCOVERED_CHANGES = {
    'specs/components/foo/acceptance/AC-FOO-001.md': None,
    'specs/components/foo/requirements/R-FOO-002.md': (
        '# R-FOO-002\n'
        '\n'
        '**R-FOO-002** — `make_foo()` MUST NOT raise.\n'
    ),
    'specs/components/foo/acceptance/AC-FOO-002.md': (
        '# AC-FOO-002\n'
        '\n'
        'Covers: R-FOO-002\n'
        'Kind: generated-test\n'
        '\n'
        '```gherkin\n'
        'Given nothing\n'
        'When make_foo() is called\n'
        'Then no exception is raised\n'
        '```\n'
    ),
}


def _names(finding, req_id):
    message = str(field(finding, "message") or "")
    file = str(field(finding, "file") or "")
    return req_id in message or file.endswith(req_id + ".md")


def _lint008(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-008"]


def test_clean_corpus_has_no_forward_traceability_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert field(report, "hard_failures") == 0
    assert _lint008(report) == []


def test_uncovered_requirement_is_fail_finding_naming_it(tmp_path):
    write_corpus(tmp_path, UNCOVERED_CHANGES)
    report = spec_linter.lint(None, tmp_path)

    findings = _lint008(report)
    naming_001 = [f for f in findings if _names(f, "R-FOO-001")]
    assert naming_001, findings
    assert all(field(f, "severity") == "fail" for f in naming_001)

    # The covered requirement is not reported.
    assert not [f for f in findings if _names(f, "R-FOO-002")], findings

    assert field(report, "hard_failures") >= 1


def test_uncovered_requirement_in_json_report(tmp_path):
    write_corpus(tmp_path, UNCOVERED_CHANGES)
    report = spec_linter.lint(None, tmp_path)
    data = report.to_json()
    if isinstance(data, str):
        data = json.loads(data)
    matching = [
        f for f in data["findings"]
        if f["rule_id"] == "R-LINT-008"
        and f["severity"] == "fail"
        and ("R-FOO-001" in f["message"]
             or str(f["file"]).endswith("R-FOO-001.md"))
    ]
    assert matching, data["findings"]
    assert data["summary"]["hard_failures"] >= 1


def test_cli_reports_uncovered_requirement_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, UNCOVERED_CHANGES)
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out)
    matching = [
        f for f in data["findings"]
        if f["rule_id"] == "R-LINT-008"
        and f["severity"] == "fail"
        and ("R-FOO-001" in f["message"]
             or str(f["file"]).endswith("R-FOO-001.md"))
    ]
    assert matching, data["findings"]