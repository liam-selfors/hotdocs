# hotdocs-criterion: sha256:d1d7ac9328bb3de04c849e6943dce7e8d01b74b46d50a3af95e29e161a4be43d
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


COMPONENT = 'specs/components/foo/component.md'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def ratified_component(open_questions_body):
    text = CLEAN_CORPUS[COMPONENT]
    text = text.replace(
        'status: draft\n',
        'status: ratified\nlast_ratified_commit: 0000000\n',
        1,
    )
    text = text.replace(
        '## Open questions\n\nNone.\n\n',
        '## Open questions\n\n' + open_questions_body,
        1,
    )
    assert 'status: ratified' in text
    return text


NON_EMPTY_OPEN_QUESTIONS = (
    '- Should a foo ever be made twice in one call?\n'
    '- What happens when the foo supply runs out?\n'
    '\n'
)


def r_lint_002_findings(report):
    return [f for f in field(report, 'findings')
            if field(f, 'rule_id') == 'R-LINT-002']


def test_ratified_with_open_questions_reports_fail_r_lint_002(tmp_path):
    write_corpus(tmp_path, {COMPONENT: ratified_component(NON_EMPTY_OPEN_QUESTIONS)})

    report = spec_linter.lint(None, tmp_path)

    found = r_lint_002_findings(report)
    assert found, 'expected an R-LINT-002 finding'
    fails = [f for f in found if field(f, 'severity') == 'fail']
    assert fails, 'expected R-LINT-002 at fail severity'
    assert any(field(f, 'file') == COMPONENT for f in fails)
    assert field(report, 'hard_failures') >= 1


def test_ratified_with_open_questions_in_json_report(tmp_path):
    write_corpus(tmp_path, {COMPONENT: ratified_component(NON_EMPTY_OPEN_QUESTIONS)})

    report = spec_linter.lint(None, tmp_path)
    data = report.to_json()
    if isinstance(data, str):
        data = json.loads(data)

    assert any(f['rule_id'] == 'R-LINT-002' and f['severity'] == 'fail'
               for f in data['findings'])
    assert data['summary']['hard_failures'] >= 1


def test_cli_ratified_with_open_questions_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, {COMPONENT: ratified_component(NON_EMPTY_OPEN_QUESTIONS)})

    code = spec_linter.main(['--format=json', '--repo-root=' + str(tmp_path)])

    assert code == 1
    out = capsys.readouterr().out
    data = json.loads(out)
    assert any(f['rule_id'] == 'R-LINT-002' and f['severity'] == 'fail'
               for f in data['findings'])


def test_ratified_with_empty_open_questions_has_no_r_lint_002(tmp_path):
    write_corpus(tmp_path, {COMPONENT: ratified_component('')})

    report = spec_linter.lint(None, tmp_path)

    assert r_lint_002_findings(report) == []


def test_draft_with_open_questions_has_no_r_lint_002(tmp_path):
    text = CLEAN_CORPUS[COMPONENT].replace(
        '## Open questions\n\nNone.\n\n',
        '## Open questions\n\n' + NON_EMPTY_OPEN_QUESTIONS,
        1,
    )
    write_corpus(tmp_path, {COMPONENT: text})

    report = spec_linter.lint(None, tmp_path)

    assert r_lint_002_findings(report) == []