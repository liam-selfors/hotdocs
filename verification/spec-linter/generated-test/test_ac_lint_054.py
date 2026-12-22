# hotdocs-criterion: sha256:10c6a3fca6543df16cafcfb8cf94577a496d8b5fbd71dbfaa12870cb5549eaf7
"""AC-LINT-054 (covers R-LINT-003): a qualified depends_on entry
(containing ':') names an upstream project's component and is never
resolved against the corpus, so R-LINT-003 reports nothing for it."""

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
STAND_IN_SOURCE = "def check(repo_root):\n    return []\n"


def _component_with(depends_on_line):
    original = CLEAN_CORPUS[COMPONENT_PATH]
    assert 'depends_on: []\n' in original
    return original.replace('depends_on: []\n', depends_on_line + '\n', 1)


def _write_stand_in(repo_root):
    path = repo_root / "gen" / "upstream-linker" / "upstream_linker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(STAND_IN_SOURCE, encoding="utf-8")


def _lint003(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-003"]


def test_qualified_id_alone_is_not_resolved(tmp_path):
    repo_root = tmp_path
    write_corpus(repo_root, {
        COMPONENT_PATH: _component_with('depends_on: ["up:comp-thing"]'),
    })
    _write_stand_in(repo_root)

    report = spec_linter.lint(None, repo_root)

    assert _lint003(report) == []
    assert field(report, "hard_failures") == 0


def test_unqualified_dangling_entry_is_reported_but_qualified_is_not(tmp_path):
    repo_root = tmp_path
    write_corpus(repo_root, {
        COMPONENT_PATH: _component_with(
            'depends_on: ["up:comp-thing", comp-nope]'),
    })
    _write_stand_in(repo_root)

    report = spec_linter.lint(None, repo_root)

    found = _lint003(report)
    assert len(found) == 1, found
    message = field(found[0], "message")
    assert "comp-nope" in message
    assert "up:comp-thing" not in message