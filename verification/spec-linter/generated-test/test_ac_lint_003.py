# hotdocs-criterion: sha256:6fff10d26189e72d5b8213be059ffda3ba6a90d82fb4b10bce1bc49fe4de4327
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
DANGLING_ID = 'comp-bar'


def dangling_changes():
    original = CLEAN_CORPUS[COMPONENT_PATH]
    assert 'depends_on: []\n' in original
    changed = original.replace(
        'depends_on: []\n', 'depends_on: [' + DANGLING_ID + ']\n'
    )
    return {COMPONENT_PATH: changed}


def lint_003_findings(findings):
    return [f for f in findings if field(f, 'rule_id') == 'R-LINT-003']


def test_clean_corpus_has_no_r_lint_003(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert lint_003_findings(field(report, 'findings')) == []


def test_dangling_depends_on_is_fail_finding_naming_id(tmp_path):
    write_corpus(tmp_path, dangling_changes())
    report = spec_linter.lint(None, tmp_path)
    findings = lint_003_findings(field(report, 'findings'))
    assert findings, 'expected an R-LINT-003 finding for the dangling id'
    naming = [f for f in findings if DANGLING_ID in field(f, 'message')]
    assert naming, [field(f, 'message') for f in findings]
    for f in naming:
        assert field(f, 'severity') == 'fail'
        assert field(f, 'file') == COMPONENT_PATH
    assert field(report, 'hard_failures') >= 1


def test_dangling_depends_on_via_cli_json(tmp_path, capsys):
    write_corpus(tmp_path, dangling_changes())
    code = spec_linter.main(['--format=json', '--repo-root=' + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    findings = [
        f for f in doc['findings']
        if f['rule_id'] == 'R-LINT-003' and DANGLING_ID in f['message']
    ]
    assert findings, doc
    assert all(f['severity'] == 'fail' for f in findings)
    assert doc['summary']['hard_failures'] >= 1