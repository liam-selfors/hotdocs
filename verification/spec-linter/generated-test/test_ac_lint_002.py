# hotdocs-criterion: sha256:2551e05c82545529f46d8c5a7ba49cac12acd5304189e24df6bee2588de34ddf
"""AC-LINT-002: a ratified component.md with a non-empty "Open questions"
section gets a fail-severity finding for R-LINT-002."""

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


COMPONENT = 'specs/components/foo/component.md'
CLEAN_OPEN_QUESTIONS = '## Open questions\n\nNone.\n'
NON_EMPTY_OPEN_QUESTIONS = (
    '## Open questions\n\n- Should a foo be blue or green?\n'
)
EMPTY_OPEN_QUESTIONS = '## Open questions\n\n'


def component_text(status, open_questions):
    text = CLEAN_CORPUS[COMPONENT]
    assert CLEAN_OPEN_QUESTIONS in text
    text = text.replace(CLEAN_OPEN_QUESTIONS, open_questions)
    if status == 'ratified':
        text = text.replace(
            'status: draft\n',
            'status: ratified\nlast_ratified_commit: 0000000\n',
        )
    return text


def lint_findings(repo_root):
    report = spec_linter.lint(None, repo_root)
    return report, list(field(report, 'findings'))


def r_lint_002(findings):
    return [f for f in findings if field(f, 'rule_id') == 'R-LINT-002']


def test_ratified_with_open_questions_has_fail_finding(tmp_path):
    write_corpus(tmp_path, {
        COMPONENT: component_text('ratified', NON_EMPTY_OPEN_QUESTIONS),
    })
    report, findings = lint_findings(tmp_path)
    hits = r_lint_002(findings)
    assert hits, findings
    fails = [f for f in hits if field(f, 'severity') == 'fail']
    assert fails, hits
    assert any(
        str(field(f, 'file')).replace('\\', '/').endswith(
            'specs/components/foo/component.md')
        for f in fails
    ), fails
    assert field(report, 'hard_failures') >= 1


def test_ratified_with_empty_open_questions_has_no_r_lint_002(tmp_path):
    write_corpus(tmp_path, {
        COMPONENT: component_text('ratified', EMPTY_OPEN_QUESTIONS),
    })
    _, findings = lint_findings(tmp_path)
    assert r_lint_002(findings) == [], findings


def test_draft_with_open_questions_has_no_r_lint_002(tmp_path):
    write_corpus(tmp_path, {
        COMPONENT: component_text('draft', NON_EMPTY_OPEN_QUESTIONS),
    })
    _, findings = lint_findings(tmp_path)
    assert r_lint_002(findings) == [], findings


def test_cli_json_reports_fail_finding_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, {
        COMPONENT: component_text('ratified', NON_EMPTY_OPEN_QUESTIONS),
    })
    code = spec_linter.main(
        ['--format=json', '--repo-root=' + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    hits = [f for f in doc['findings'] if f['rule_id'] == 'R-LINT-002']
    assert any(f['severity'] == 'fail' for f in hits), doc
    assert doc['summary']['hard_failures'] >= 1