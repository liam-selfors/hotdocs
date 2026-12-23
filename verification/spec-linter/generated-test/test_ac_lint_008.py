# hotdocs-criterion: sha256:4e88ecaed463dc5b05d3937c42c379652c436cd4383f04c3b8c9955097194676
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


def lint008(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-008"]


def test_clean_corpus_has_no_forward_traceability_finding(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert lint008(report) == []


def test_uncovered_requirement_is_a_fail_finding_naming_it(tmp_path):
    write_corpus(tmp_path, {
        "specs/components/foo/acceptance/AC-FOO-001.md": None,
    })
    report = spec_linter.lint(None, tmp_path)
    found = lint008(report)
    assert found, "expected an R-LINT-008 finding"
    naming = [f for f in found if "R-FOO-001" in field(f, "message")]
    assert len(naming) == 1
    finding = naming[0]
    assert field(finding, "severity") == "fail"
    assert field(finding, "file") == REQ_FILE
    assert field(finding, "line") == 1
    assert field(report, "hard_failures") >= 1


def test_uncovered_requirement_json_report_and_exit_code(tmp_path, capsys):
    write_corpus(tmp_path, {
        "specs/components/foo/acceptance/AC-FOO-001.md": None,
    })
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    matches = [f for f in doc["findings"]
               if f["rule_id"] == "R-LINT-008" and "R-FOO-001" in f["message"]]
    assert len(matches) == 1
    assert matches[0]["severity"] == "fail"
    assert matches[0]["file"] == REQ_FILE
    assert matches[0]["line"] == 1
    assert doc["summary"]["hard_failures"] >= 1


def test_readme_under_requirements_is_not_reported(tmp_path):
    write_corpus(tmp_path, {
        "specs/components/foo/requirements/README.md": (
            "# Requirements\n"
            "\n"
            "Scaffolding only.\n"
        ),
    })
    report = spec_linter.lint(None, tmp_path)
    assert lint008(report) == []