# hotdocs-criterion: sha256:aebd5d8b24e91a30bc3d6a8a63942634289e2248a8b68007cf1c700ef970932b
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


COMPONENT = 'specs/components/foo/component.md'
# '---'(1) id(2) title(3) status(4) owners(5) depends_on(6) drivers(7)
DRIVERS_LINE = 7


def component_with_drivers(drivers_text):
    text = CLEAN_CORPUS[COMPONENT]
    old = 'depends_on: []\n'
    assert text.count(old) == 1
    new_text = text.replace(old, old + 'drivers: ' + drivers_text + '\n')
    lines = new_text.splitlines()
    assert lines[DRIVERS_LINE - 1] == 'drivers: ' + drivers_text
    return new_text


MINE_DEFINITION = (
    '---\n'
    'id: arch-test-driver-mine\n'
    'title: Test Driver mine\n'
    'status: draft\n'
    'owners: [team-a]\n'
    'depends_on: []\n'
    '---\n'
    '\n'
    '# Test Driver mine\n'
    '\n'
    '## Purpose\n'
    '\n'
    'Drives the mine test driver.\n'
)


def findings_on_drivers_line(report):
    out = []
    for f in field(report, "findings"):
        if (str(field(f, "file")).replace("\\", "/") == COMPONENT
                and field(f, "line") == DRIVERS_LINE):
            out.append(f)
    return out


@pytest.mark.parametrize(
    "drivers_text, extra, expected_message",
    [
        ("[Bad_Name]", {}, "driver 'Bad_Name' is not a driver name"),
        ("[nodrv]", {}, "test driver 'nodrv' has no definition or adapter"),
        (
            "[mine]",
            {"specs/architecture/test-driver-mine.md": MINE_DEFINITION},
            "test driver 'mine' is defined in this repository; "
            "depends_on must list comp-driver-mine",
        ),
    ],
)
def test_bad_drivers_item_gives_exactly_one_fail(tmp_path, drivers_text, extra,
                                                  expected_message):
    changes = {COMPONENT: component_with_drivers(drivers_text)}
    changes.update(extra)
    write_corpus(tmp_path, changes)

    report = spec_linter.lint(None, tmp_path)

    on_line = findings_on_drivers_line(report)
    assert len(on_line) == 1, [
        (field(f, "severity"), field(f, "message")) for f in on_line
    ]
    finding = on_line[0]
    assert field(finding, "severity") == "fail"
    assert field(finding, "message") == expected_message
    assert field(report, "hard_failures") >= 1


def test_drivers_item_with_planted_adapter_gives_no_finding(tmp_path):
    write_corpus(tmp_path, {COMPONENT: component_with_drivers("[fake]")})
    adapter = tmp_path / "gen" / "driver-fake" / "driver_fake.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text("X = 1\n", encoding="utf-8")
    assert not (tmp_path / "specs" / "architecture" / "test-driver-fake.md").exists()

    report = spec_linter.lint(None, tmp_path)

    on_line = findings_on_drivers_line(report)
    assert on_line == [], [
        (field(f, "severity"), field(f, "message")) for f in on_line
    ]