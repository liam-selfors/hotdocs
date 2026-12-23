# hotdocs-criterion: sha256:d2e40f7e3f4f79c853c30d1b06f52b7eb48f3760d80d081ae5301716c5830acf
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


GUARANTEES = 'specs/components/foo/interface/guarantees/'


def r017_findings(report):
    return [f for f in field(report, "findings") if field(f, "rule_id") == "R-LINT-017"]


def test_heading_mismatch_is_fail_finding(tmp_path):
    write_corpus(tmp_path, {
        GUARANTEES + 'G-FOO-001.md': (
            '# G-FOO-002\n'
            '\n'
            '`make_foo()` MUST always return the same string.\n'
        ),
    })
    report = spec_linter.lint(None, tmp_path)
    found = r017_findings(report)
    fails = [f for f in found if field(f, "severity") == "fail"]
    assert fails, [
        (field(f, "rule_id"), field(f, "severity"), field(f, "message"))
        for f in field(report, "findings")
    ]
    assert any(str(field(f, "file")).replace("\\", "/").endswith("G-FOO-001.md") for f in fails)
    assert field(report, "hard_failures") >= 1


def test_heading_mismatch_cli_exit_code(tmp_path, capsys):
    write_corpus(tmp_path, {
        GUARANTEES + 'G-FOO-001.md': (
            '# G-FOO-002\n'
            '\n'
            '`make_foo()` MUST always return the same string.\n'
        ),
    })
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out)
    assert any(
        f["rule_id"] == "R-LINT-017" and f["severity"] == "fail"
        for f in data["findings"]
    )


def test_matching_guarantee_is_clean(tmp_path):
    write_corpus(tmp_path, {
        GUARANTEES + 'G-FOO-001.md': (
            '# G-FOO-001\n'
            '\n'
            '`make_foo()` MUST always return the same string.\n'
        ),
    })
    report = spec_linter.lint(None, tmp_path)
    assert r017_findings(report) == []


def test_ignored_files_give_no_r017(tmp_path):
    text = '# Notes\n\nThese are informal notes about foo.\n'
    write_corpus(tmp_path, {
        GUARANTEES + 'README.md': text,
        GUARANTEES + 'notes.txt': text,
        GUARANTEES + 'old/G-FOO-009.md': text,
    })
    report = spec_linter.lint(None, tmp_path)
    assert r017_findings(report) == [], [
        (field(f, "file"), field(f, "message")) for f in r017_findings(report)
    ]