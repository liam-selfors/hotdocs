# hotdocs-criterion: sha256:b9e3d9022ec41d1219e8f072568b0d1b306f74b4017ecb3cd776152b9425e87d
"""AC-LINT-042 (covers R-LINT-036): drivers frontmatter items are checked."""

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

MINE_DEFINITION = (
    '---\n'
    'id: arch-test-driver-mine\n'
    'title: Test Driver Mine\n'
    'status: draft\n'
    'owners: [team-a]\n'
    'depends_on: []\n'
    '---\n'
    '\n'
    '# Test Driver Mine\n'
    '\n'
    '## Purpose\n'
    '\n'
    'Drives the mine criteria.\n'
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def component_with_drivers(drivers_line):
    text = CLEAN_CORPUS[COMPONENT]
    marker = 'sealed: false\n'
    assert marker in text
    return text.replace(marker, marker + drivers_line + '\n', 1)


def drivers_line_number(text):
    for i, line in enumerate(text.splitlines(), start=1):
        if line.startswith('drivers:'):
            return i
    raise AssertionError('no drivers line')


def norm(path):
    return str(path).replace('\\', '/')


def findings_on_line(report, line):
    out = []
    for f in field(report, 'findings'):
        if norm(field(f, 'file')) == COMPONENT and field(f, 'line') == line:
            out.append(f)
    return out


def test_clean_corpus_has_no_findings(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert field(report, 'hard_failures') == 0


@pytest.mark.parametrize(
    'item, extra, expected',
    [
        ('Bad_Name', {}, "driver 'Bad_Name' is not a driver name"),
        ('nodrv', {}, "test driver 'nodrv' has no definition or adapter"),
        (
            'mine',
            {'specs/architecture/test-driver-mine.md': MINE_DEFINITION},
            "test driver 'mine' is defined in this repository; "
            "depends_on must list comp-driver-mine",
        ),
    ],
)
def test_bad_driver_item_gives_one_fail_on_drivers_line(tmp_path, item, extra, expected):
    text = component_with_drivers('drivers: [' + item + ']')
    changes = {COMPONENT: text}
    changes.update(extra)
    write_corpus(tmp_path, changes)
    line = drivers_line_number(text)

    report = spec_linter.lint(None, tmp_path)
    on_line = findings_on_line(report, line)

    assert len(on_line) == 1, [
        (field(f, 'rule_id'), field(f, 'message')) for f in on_line
    ]
    finding = on_line[0]
    assert field(finding, 'severity') == 'fail'
    assert field(finding, 'message') == expected
    assert field(report, 'hard_failures') >= 1


def test_adapter_only_driver_gives_no_finding(tmp_path):
    text = component_with_drivers('drivers: [fake]')
    write_corpus(tmp_path, {COMPONENT: text})
    adapter = tmp_path / 'gen' / 'driver-fake' / 'driver_fake.py'
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text('VALUE = ' + repr('fake driver') + '\n', encoding='utf-8')
    assert not (tmp_path / 'specs' / 'architecture' / 'test-driver-fake.md').exists()
    line = drivers_line_number(text)

    report = spec_linter.lint(None, tmp_path)
    on_line = findings_on_line(report, line)

    assert on_line == [], [
        (field(f, 'rule_id'), field(f, 'message')) for f in on_line
    ]