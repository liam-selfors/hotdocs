# hotdocs-criterion: sha256:437be826db2dab39751ae0ce29910780d848b5e950bcee80a6a7ebc00cd8819e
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


COMPONENT_PATH = 'specs/components/foo/component.md'


def _ratified_with_open_question():
    text = CLEAN_CORPUS[COMPONENT_PATH]
    old_status = 'status: draft\n'
    new_status = 'status: ratified\n' + 'last_ratified_commit: 0000000\n'
    assert old_status in text
    text = text.replace(old_status, new_status, 1)
    old_oq = '## Open questions\n\nNone.\n'
    new_oq = '## Open questions\n\n' + '- Should a foo also be able to make a bar?\n'
    assert old_oq in text
    text = text.replace(old_oq, new_oq, 1)
    return text


def _lint_002_fails(findings):
    return [
        f for f in findings
        if field(f, "rule_id") == "R-LINT-002" and field(f, "severity") == "fail"
    ]


def test_clean_draft_corpus_has_no_r_lint_002(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    findings = field(report, "findings")
    assert [f for f in findings if field(f, "rule_id") == "R-LINT-002"] == []


def test_ratified_with_open_questions_fails_r_lint_002(tmp_path):
    write_corpus(tmp_path, {COMPONENT_PATH: _ratified_with_open_question()})
    report = spec_linter.lint(None, tmp_path)
    findings = field(report, "findings")
    matches = _lint_002_fails(findings)
    assert matches, "expected a fail-severity R-LINT-002 finding, got: " + repr(findings)
    assert field(report, "hard_failures") >= 1


def test_ratified_with_open_questions_fails_via_cli(tmp_path, capsys):
    write_corpus(tmp_path, {COMPONENT_PATH: _ratified_with_open_question()})
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    matches = _lint_002_fails(doc["findings"])
    assert matches, "expected a fail-severity R-LINT-002 finding, got: " + repr(doc)
    assert doc["summary"]["hard_failures"] >= 1