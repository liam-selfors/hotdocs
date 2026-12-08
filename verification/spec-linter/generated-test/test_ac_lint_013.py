# hotdocs-criterion: sha256:82be8325c5fdd20a690889675aa5b2722085151b9fdac492367963de36b7cb58
import json

import pytest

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


VAR_PATH = 'specs/vars/VAR-TEST-TOKEN.md'


def var_text(sensitivity, extra_lines):
    return (
        '---\n'
        'id: VAR-TEST-TOKEN\n'
        'title: Test token\n'
        'status: draft\n'
        'owners: [team-a]\n'
        '---\n'
        '\n'
        '# Test token\n'
        '\n'
        '- name: VAR-TEST-TOKEN\n'
        '- required\n'
        '- type: string\n'
        '- description: A token used by tests.\n'
        '- sensitivity: ' + sensitivity + '\n'
        + ''.join(extra_lines)
    )


def lint013_findings(report):
    return [f for f in field(report, 'findings')
            if field(f, 'rule_id') == 'R-LINT-013']


def test_secret_var_with_default_fails_r_lint_013(tmp_path):
    write_corpus(tmp_path, {
        VAR_PATH: var_text('secret', ['- default: hunter2\n']),
    })
    report = spec_linter.lint(None, tmp_path)
    found = lint013_findings(report)
    assert found, 'expected an R-LINT-013 finding'
    fails = [f for f in found if field(f, 'severity') == 'fail']
    assert fails, 'expected R-LINT-013 finding to have fail severity'
    assert any(field(f, 'file') == VAR_PATH for f in fails)
    assert field(report, 'hard_failures') >= 1


def test_secret_var_with_example_also_fails_r_lint_013(tmp_path):
    write_corpus(tmp_path, {
        VAR_PATH: var_text('secret', ['- example: abc123\n']),
    })
    report = spec_linter.lint(None, tmp_path)
    fails = [f for f in lint013_findings(report)
             if field(f, 'severity') == 'fail']
    assert fails


def test_secret_var_without_default_has_no_r_lint_013(tmp_path):
    write_corpus(tmp_path, {
        VAR_PATH: var_text('secret', []),
    })
    report = spec_linter.lint(None, tmp_path)
    assert lint013_findings(report) == []


def test_non_secret_var_with_default_has_no_r_lint_013(tmp_path):
    write_corpus(tmp_path, {
        VAR_PATH: var_text('non-secret', ['- default: hello\n']),
    })
    report = spec_linter.lint(None, tmp_path)
    assert lint013_findings(report) == []


def test_cli_reports_r_lint_013_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, {
        VAR_PATH: var_text('secret', ['- default: hunter2\n']),
    })
    code = spec_linter.main(['--format=json', '--repo-root=' + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    fails = [f for f in doc['findings']
             if f['rule_id'] == 'R-LINT-013' and f['severity'] == 'fail']
    assert fails
    assert doc['summary']['hard_failures'] >= 1