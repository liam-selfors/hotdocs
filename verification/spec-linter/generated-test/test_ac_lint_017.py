# hotdocs-criterion: sha256:941f7e4077cf2a968f5ac55b90a8360b7d3a0b2508f99198f96881720561228c
import json
from pathlib import Path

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


GUARANTEE_REL = "specs/components/foo/interface/guarantees/G-FOO-001.md"

MISMATCHED_GUARANTEE = (
    '# G-FOO-002\n'
    '\n'
    '**G-FOO-002** — `make_foo()` MUST always return the same string.\n'
)

MATCHING_GUARANTEE = (
    '# G-FOO-001\n'
    '\n'
    '**G-FOO-001** — `make_foo()` MUST always return the same string.\n'
)


def r017_findings(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-017"]


def test_mismatched_guarantee_heading_is_a_fail_finding(tmp_path):
    write_corpus(tmp_path, {GUARANTEE_REL: MISMATCHED_GUARANTEE})

    report = spec_linter.lint(None, tmp_path)

    found = r017_findings(report)
    assert found, "expected an R-LINT-017 finding"
    fails = [f for f in found if field(f, "severity") == "fail"]
    assert fails, "expected R-LINT-017 finding with severity fail"
    assert any(str(field(f, "file")).replace("\\", "/").endswith("G-FOO-001.md")
               for f in fails)
    assert field(report, "hard_failures") >= 1


def test_mismatched_guarantee_when_linting_the_file_itself(tmp_path):
    write_corpus(tmp_path, {GUARANTEE_REL: MISMATCHED_GUARANTEE})

    report = spec_linter.lint([tmp_path / GUARANTEE_REL], tmp_path)

    fails = [f for f in r017_findings(report)
             if field(f, "severity") == "fail"]
    assert fails


def test_matching_guarantee_heading_has_no_r_lint_017_finding(tmp_path):
    write_corpus(tmp_path, {GUARANTEE_REL: MATCHING_GUARANTEE})

    report = spec_linter.lint(None, tmp_path)

    assert r017_findings(report) == []


def test_cli_json_report_contains_fail_finding(tmp_path, capsys):
    write_corpus(tmp_path, {GUARANTEE_REL: MISMATCHED_GUARANTEE})

    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])

    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    fails = [f for f in doc["findings"]
             if f["rule_id"] == "R-LINT-017" and f["severity"] == "fail"]
    assert fails
    assert doc["summary"]["hard_failures"] >= 1