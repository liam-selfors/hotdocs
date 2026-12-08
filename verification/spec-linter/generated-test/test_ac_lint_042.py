# hotdocs-criterion: sha256:ef44b7c42b5624886d2227f04705b8ccf7dd264258b1ca1477ecca8fbb440bd7
from pathlib import Path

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


COMPONENT = 'specs/components/foo/component.md'

DRIVER_MINE_DOC = (
    '---\n'
    'id: arch-test-driver-mine\n'
    'title: Test driver mine\n'
    'status: draft\n'
    'owners: [team-a]\n'
    'depends_on: []\n'
    '---\n'
    '\n'
    '# Test driver mine\n'
    '\n'
    'A test driver defined in this repository.\n'
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def component_with_drivers(items_text):
    original = CLEAN_CORPUS[COMPONENT]
    text = original.replace(
        'sealed: false\n', 'sealed: false\n' + 'drivers: ' + items_text + '\n', 1
    )
    assert text != original
    lines = text.splitlines()
    line_no = next(
        i + 1 for i, line in enumerate(lines) if line.startswith('drivers:')
    )
    return text, line_no


def findings_on_line(report, line_no):
    out = []
    for f in field(report, 'findings'):
        if field(f, 'file') == COMPONENT and int(field(f, 'line')) == line_no:
            out.append(f)
    return out


def test_clean_corpus_precondition(tmp_path):
    repo_root = tmp_path / 'repo'
    repo_root.mkdir()
    write_corpus(repo_root)
    report = spec_linter.lint(None, repo_root)
    assert field(report, 'hard_failures') == 0


@pytest.mark.parametrize(
    'items_text, extra, expected',
    [
        ('[Bad_Name]', {}, "driver 'Bad_Name' is not a driver name"),
        ('[nodrv]', {}, "test driver 'nodrv' has no definition or adapter"),
        (
            '[mine]',
            {'specs/architecture/test-driver-mine.md': DRIVER_MINE_DOC},
            "test driver 'mine' is defined in this repository; "
            "depends_on must list comp-driver-mine",
        ),
    ],
)
def test_bad_driver_item_gives_one_fail_on_drivers_line(
    tmp_path, items_text, extra, expected
):
    repo_root = tmp_path / 'repo'
    repo_root.mkdir()
    text, line_no = component_with_drivers(items_text)
    changes = {COMPONENT: text}
    changes.update(extra)
    write_corpus(repo_root, changes)

    report = spec_linter.lint(None, repo_root)

    on_line = findings_on_line(report, line_no)
    fails = [f for f in on_line if field(f, 'severity') == 'fail']
    assert len(fails) == 1, [
        (field(f, 'rule_id'), field(f, 'severity'), field(f, 'message'))
        for f in on_line
    ]
    assert field(fails[0], 'message') == expected
    assert field(fails[0], 'rule_id') == 'R-LINT-036'


def test_driver_with_repo_adapter_and_no_definition_has_no_finding(tmp_path):
    repo_root = tmp_path / 'repo'
    repo_root.mkdir()
    text, line_no = component_with_drivers('[fake]')
    write_corpus(repo_root, {COMPONENT: text})
    adapter = repo_root / 'gen' / 'driver-fake' / 'driver_fake.py'
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text('VALUE = 1\n', encoding='utf-8')
    assert not (repo_root / 'specs' / 'architecture' / 'test-driver-fake.md').exists()

    report = spec_linter.lint(None, repo_root)

    on_line = findings_on_line(report, line_no)
    assert on_line == [], [
        (field(f, 'rule_id'), field(f, 'severity'), field(f, 'message'))
        for f in on_line
    ]