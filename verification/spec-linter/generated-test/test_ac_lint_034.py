# hotdocs-criterion: sha256:44c19982832cb53658366c454273f6790357817832b0095d7859511b64af8a80
"""AC-LINT-034 (covers R-LINT-015): a Definitions entry that names a glossary
term without copying it is judged by the injected judge, and is reported as
`skipped` when there is no judge or the judge cannot decide."""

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


COMPONENT_MD = 'specs/components/foo/component.md'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def changes():
    glossary = (
        '# Glossary\n'
        '\n'
        '- **Foo** — a made thing.\n'
    )
    component = CLEAN_CORPUS[COMPONENT_MD].replace(
        'No deltas from `specs/glossary.md`.\n',
        '- **Foo** — a widget the team sells by weight.\n',
    )
    assert component != CLEAN_CORPUS[COMPONENT_MD]
    cli = (
        '# CLI\n'
        '\n'
        '```\n'
        'foo [--bar]\n'
        '```\n'
    )
    return {
        'specs/glossary.md': glossary,
        COMPONENT_MD: component,
        'specs/components/foo/interface/cli.md': cli,
    }


def build(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_corpus(repo_root, changes())
    return repo_root


def severity_of(finding):
    return str(field(finding, "severity"))


def lint015(findings):
    return [
        f for f in findings
        if field(f, "rule_id") == "R-LINT-015"
        and field(f, "file") == COMPONENT_MD
    ]


def count(findings, severity):
    return sum(1 for f in findings if severity_of(f) == severity)


def json_lint015(report):
    data = report.to_json()
    assert isinstance(data, dict)
    return [
        f for f in data["findings"]
        if f["rule_id"] == "R-LINT-015" and f["file"] == COMPONENT_MD
    ]


def test_no_judge_reports_skipped_and_counts_match(tmp_path):
    repo_root = build(tmp_path)
    report = spec_linter.lint(None, repo_root)
    findings = list(field(report, "findings"))

    entry = lint015(findings)
    assert len(entry) == 1, findings
    assert severity_of(entry[0]) == "skipped"

    fails = count(findings, "fail")
    warns = count(findings, "warn")
    skips = count(findings, "skipped")
    assert field(report, "hard_failures") == fails
    assert field(report, "warnings") == warns
    assert field(report, "skipped") == skips
    assert skips >= 1
    assert warns >= 1

    data = report.to_json()
    assert isinstance(data, dict)
    assert data["summary"] == {
        "hard_failures": fails,
        "warnings": warns,
        "skipped": skips,
    }

    entry_json = json_lint015(report)
    assert len(entry_json) == 1
    assert entry_json[0]["severity"] == "skipped"
    assert "rationale" not in entry_json[0]


def test_strict_counts_warn_findings_as_hard_failures(tmp_path):
    repo_root = build(tmp_path)
    report = spec_linter.lint(None, repo_root, strict=True)
    findings = list(field(report, "findings"))
    warns = count(findings, "warn")
    assert warns >= 1
    assert field(report, "hard_failures") == warns


def test_judge_conflict_is_fail_with_rationale(tmp_path):
    repo_root = build(tmp_path)

    def judge(term, local_text, glossary_text):
        return (True, "contradicts the glossary")

    report = spec_linter.lint(None, repo_root, judge=judge)
    findings = list(field(report, "findings"))
    entry = lint015(findings)
    assert len(entry) == 1, findings
    assert severity_of(entry[0]) == "fail"

    entry_json = json_lint015(report)
    assert len(entry_json) == 1
    assert entry_json[0]["severity"] == "fail"
    assert entry_json[0]["rationale"] == "contradicts the glossary"


def test_judge_consistent_gives_no_finding(tmp_path):
    repo_root = build(tmp_path)

    def judge(term, local_text, glossary_text):
        return (False, "consistent")

    report = spec_linter.lint(None, repo_root, judge=judge)
    findings = list(field(report, "findings"))
    assert lint015(findings) == []
    assert json_lint015(report) == []


def test_judge_returning_none_is_skipped_without_rationale(tmp_path):
    repo_root = build(tmp_path)

    def judge(term, local_text, glossary_text):
        return None

    report = spec_linter.lint(None, repo_root, judge=judge)
    findings = list(field(report, "findings"))
    entry = lint015(findings)
    assert len(entry) == 1, findings
    assert severity_of(entry[0]) == "skipped"

    entry_json = json_lint015(report)
    assert len(entry_json) == 1
    assert entry_json[0]["severity"] == "skipped"
    assert "rationale" not in entry_json[0]