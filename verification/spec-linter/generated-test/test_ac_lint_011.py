# hotdocs-criterion: sha256:9a8d70c77a9ce7b64f064d333b97d0c1ef6321e95b5009bb707c43987518326d
"""AC-LINT-011: a Definitions entry that near-verbatim copies a glossary
definition (token-overlap ratio >= 0.8) is a fail-severity R-LINT-011 finding."""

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


GLOSSARY_DEF = (
    'a reusable unit of foo making that holds exactly one bar, is '
    'identified by its unique name, and never changes after creation.'
)

GLOSSARY = (
    '# Glossary\n'
    '\n'
    'Canonical vocabulary for this spec corpus.\n'
    '\n'
    '- **Widget** — ' + GLOSSARY_DEF + '\n'
)

COMPONENT_PATH = 'specs/components/foo/component.md'


def component_with_definitions(definitions_text):
    original = CLEAN_CORPUS[COMPONENT_PATH]
    old = '## Definitions\n\nNo deltas from `specs/glossary.md`.\n'
    assert old in original
    return original.replace(old, '## Definitions\n\n' + definitions_text + '\n')


def r011_fails(report):
    return [
        f for f in field(report, 'findings')
        if field(f, 'rule_id') == 'R-LINT-011' and field(f, 'severity') == 'fail'
    ]


def test_verbatim_copy_of_glossary_definition_fails(tmp_path):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        COMPONENT_PATH: component_with_definitions(
            '- **Widget** — ' + GLOSSARY_DEF),
    })
    report = spec_linter.lint(None, tmp_path)
    fails = r011_fails(report)
    assert fails, [
        (field(f, 'rule_id'), field(f, 'severity'), field(f, 'message'))
        for f in field(report, 'findings')
    ]
    assert field(report, 'hard_failures') >= 1
    assert any(field(f, 'file') == COMPONENT_PATH for f in fails)


def test_near_verbatim_copy_one_word_changed_fails(tmp_path):
    near = GLOSSARY_DEF.replace('exactly', 'precisely')
    assert near != GLOSSARY_DEF
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        COMPONENT_PATH: component_with_definitions('- **Widget** — ' + near),
    })
    report = spec_linter.lint(None, tmp_path)
    assert r011_fails(report)
    assert field(report, 'hard_failures') >= 1


def test_dissimilar_delta_is_not_r011(tmp_path):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        COMPONENT_PATH: component_with_definitions(
            '- **Widget** — within this component, cached per request '
            'in memory and discarded when the request ends.'),
    })
    report = spec_linter.lint(None, tmp_path)
    assert r011_fails(report) == []


def test_glossary_without_definitions_copy_has_no_r011(tmp_path):
    write_corpus(tmp_path, {'specs/glossary.md': GLOSSARY})
    report = spec_linter.lint(None, tmp_path)
    assert r011_fails(report) == []


def test_cli_reports_r011_fail_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        COMPONENT_PATH: component_with_definitions(
            '- **Widget** — ' + GLOSSARY_DEF),
    })
    code = spec_linter.main(['--format=json', '--repo-root=' + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out)
    assert any(
        f['rule_id'] == 'R-LINT-011' and f['severity'] == 'fail'
        for f in data['findings']
    )
    assert data['summary']['hard_failures'] >= 1