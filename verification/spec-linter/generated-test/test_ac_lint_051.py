# hotdocs-criterion: sha256:09f651c0bd274c3208f1707b80e9d7fb9aaccfa9a97a77f7ae46c0f0520a87f2
"""AC-LINT-051: shared blocks need a unique valid name and a Tested by line
naming a component whose interface/library.md implements the document."""

from pathlib import Path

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


LIBRARY_IMPLEMENTING_LOADER = (
    '# Library\n'
    '\n'
    'One module file, `foo.py`.\n'
    '\n'
    '```\n'
    'make_foo() -> str\n'
    '```\n'
    '\n'
    'Implements: `specs/architecture/loader.md`\n'
)


def architecture_doc(doc_id, title, tested_by):
    # Lines 1-6 frontmatter, line 7 opening fence, line 9 closing fence,
    # line 10 the Tested by line.
    return (
        '---\n'                          # 1
        'id: ' + doc_id + '\n'           # 2
        'title: ' + title + '\n'         # 3
        'status: draft\n'                # 4
        'owners: [team-a]\n'             # 5
        '---\n'                          # 6
        '```python shared=finder\n'      # 7
        'def find():\n'                  # 8
        '```\n'                          # 9
        'Tested by: ' + tested_by + '\n'  # 10
        '\n'
        '# ' + title + '\n'
        '\n'
        'A shared finder.\n'
    )


def base_changes(tested_by):
    return {
        'specs/components/foo/interface/library.md': LIBRARY_IMPLEMENTING_LOADER,
        'specs/architecture/loader.md': architecture_doc(
            'arch-loader', 'Loader', tested_by),
    }


def rule_039(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-039"]


def test_tested_by_implementing_component_gives_no_finding(tmp_path):
    repo_root = Path(tmp_path)
    write_corpus(repo_root, base_changes('comp-foo'))
    report = spec_linter.lint(None, repo_root)
    assert rule_039(report) == []


def test_tested_by_non_implementing_component_fails(tmp_path):
    repo_root = Path(tmp_path)
    write_corpus(repo_root, base_changes('comp-bar'))
    report = spec_linter.lint(None, repo_root)
    found = rule_039(report)
    assert len(found) == 1, found
    finding = found[0]
    assert field(finding, "severity") == "fail"
    assert field(finding, "file") == "specs/architecture/loader.md"
    assert "shared block finder: needs a Tested by line" in field(finding, "message")
    assert field(finding, "line") == 7


def test_shared_name_used_twice_fails(tmp_path):
    repo_root = Path(tmp_path)
    changes = base_changes('comp-foo')
    changes['specs/architecture/other.md'] = architecture_doc(
        'arch-other', 'Other', 'comp-foo')
    write_corpus(repo_root, changes)
    report = spec_linter.lint(None, repo_root)
    found = rule_039(report)
    assert any("name used twice" in field(f, "message") for f in found), found
    for f in found:
        if "name used twice" in field(f, "message"):
            assert field(f, "severity") == "fail"
            assert field(f, "file") in (
                "specs/architecture/loader.md",
                "specs/architecture/other.md",
            )