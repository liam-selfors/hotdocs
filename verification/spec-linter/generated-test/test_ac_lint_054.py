# hotdocs-criterion: sha256:cd5d31d3e000f30f58f651bb263118d317f53f34881d727b00a1d68e031bb991
"""AC-LINT-054: a qualified depends_on entry (containing ':') is never
resolved against the corpus and gets no R-LINT-003 finding (R-LINT-003)."""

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


STAND_IN = "def check(repo_root):\n    return []\n"
COMPONENT_PATH = 'specs/components/foo/component.md'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_stand_in(repo_root):
    path = repo_root / "gen" / "upstream-linker" / "upstream_linker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(STAND_IN, encoding="utf-8")


def corpus_with_depends_on(repo_root, line):
    original = CLEAN_CORPUS[COMPONENT_PATH]
    assert 'depends_on: []\n' in original
    changed = original.replace('depends_on: []\n', line + '\n', 1)
    write_corpus(repo_root, {COMPONENT_PATH: changed})
    write_stand_in(repo_root)


def lint003(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-003"]


def test_qualified_id_alone_is_not_resolved(tmp_path):
    corpus_with_depends_on(tmp_path, 'depends_on: ["up:comp-thing"]')

    report = spec_linter.lint(None, tmp_path)

    assert lint003(report) == []
    assert field(report, "hard_failures") == 0


def test_only_unqualified_dangling_entry_is_reported(tmp_path):
    corpus_with_depends_on(tmp_path, 'depends_on: ["up:comp-thing", comp-nope]')

    report = spec_linter.lint(None, tmp_path)

    found = lint003(report)
    assert len(found) == 1
    message = field(found[0], "message")
    assert "comp-nope" in message
    assert "up:comp-thing" not in message