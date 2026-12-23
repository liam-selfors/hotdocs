# hotdocs-criterion: sha256:baa8d8637d70790fd643f61f42a03e083935aa6c91047e5333d4227c5167b82a
"""AC-LINT-003: a dangling depends_on id yields a fail-severity R-LINT-003 finding."""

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


DANGLING_ID = "comp-ghost-nowhere"
COMPONENT_PATH = "specs/components/foo/component.md"


def dangling_changes():
    text = CLEAN_CORPUS[COMPONENT_PATH].replace(
        "depends_on: []\n", "depends_on: [" + DANGLING_ID + "]\n"
    )
    assert DANGLING_ID in text
    return {COMPONENT_PATH: text}


def r003_findings(report):
    return [f for f in field(report, "findings") if field(f, "rule_id") == "R-LINT-003"]


def test_clean_corpus_has_no_r_lint_003(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert r003_findings(report) == []
    assert field(report, "hard_failures") == 0


def test_dangling_depends_on_gives_fail_finding_naming_id(tmp_path):
    write_corpus(tmp_path, dangling_changes())
    # Sanity: no spec file anywhere under specs/ declares the dangling id.
    for p in (tmp_path / "specs").rglob("*.md"):
        if p.relative_to(tmp_path).as_posix() != COMPONENT_PATH:
            assert DANGLING_ID not in p.read_text(encoding="utf-8")

    report = spec_linter.lint(None, tmp_path)
    findings = r003_findings(report)
    matching = [
        f for f in findings
        if field(f, "severity") == "fail" and DANGLING_ID in field(f, "message")
    ]
    assert matching, [
        (field(f, "rule_id"), field(f, "severity"), field(f, "message"))
        for f in field(report, "findings")
    ]
    assert field(matching[0], "file") == COMPONENT_PATH
    assert field(report, "hard_failures") >= 1


def test_dangling_depends_on_json_report(tmp_path):
    write_corpus(tmp_path, dangling_changes())
    report = spec_linter.lint(None, tmp_path)
    data = report.to_json()
    assert isinstance(data, dict)
    hits = [
        f for f in data["findings"]
        if f["rule_id"] == "R-LINT-003"
        and f["severity"] == "fail"
        and DANGLING_ID in f["message"]
    ]
    assert hits
    assert data["summary"]["hard_failures"] >= 1


def test_cli_reports_dangling_id_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, dangling_changes())
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out)
    hits = [
        f for f in data["findings"]
        if f["rule_id"] == "R-LINT-003"
        and f["severity"] == "fail"
        and DANGLING_ID in f["message"]
    ]
    assert hits


def test_cli_text_line_names_dangling_id(tmp_path, capsys):
    write_corpus(tmp_path, dangling_changes())
    code = spec_linter.main(["--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    lines = [
        line for line in out.splitlines()
        if " fail R-LINT-003: " in line and DANGLING_ID in line
    ]
    assert lines, out
    assert lines[0].startswith(COMPONENT_PATH + ":")