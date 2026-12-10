# hotdocs-criterion: sha256:f6d7c0ca26735874fea33ad572547a3b7c121713b9594b797ecf359647877812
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


DANGLING_ID = "comp-nonexistent-bar"
COMPONENT_PATH = "specs/components/foo/component.md"


def _dangling_corpus(repo_root):
    original = CLEAN_CORPUS[COMPONENT_PATH]
    assert "depends_on: []\n" in original
    changed = original.replace(
        "depends_on: []\n", "depends_on: [" + DANGLING_ID + "]\n"
    )
    write_corpus(repo_root, {COMPONENT_PATH: changed})


def _r003_fail_findings(findings):
    return [
        f for f in findings
        if field(f, "rule_id") == "R-LINT-003"
        and field(f, "severity") == "fail"
    ]


def test_clean_corpus_has_no_r_lint_003_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, "findings"))
    assert [f for f in findings if field(f, "rule_id") == "R-LINT-003"] == []


def test_dangling_depends_on_is_fail_finding_naming_the_id(tmp_path):
    _dangling_corpus(tmp_path)

    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, "findings"))

    matching = _r003_fail_findings(findings)
    assert matching, "no fail-severity R-LINT-003 finding in " + repr(findings)
    naming = [f for f in matching if DANGLING_ID in field(f, "message")]
    assert naming, "no R-LINT-003 finding names " + repr(DANGLING_ID) + ": " + repr(matching)
    assert any(
        str(field(f, "file")).replace("\\", "/").endswith(COMPONENT_PATH)
        for f in naming
    )
    assert field(report, "hard_failures") >= 1


def test_cli_json_report_contains_dangling_finding_and_exits_1(tmp_path, capsys):
    _dangling_corpus(tmp_path)

    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out

    assert code == 1
    report = json.loads(out)
    matching = _r003_fail_findings(report["findings"])
    assert any(DANGLING_ID in f["message"] for f in matching), repr(report)
    assert report["summary"]["hard_failures"] >= 1