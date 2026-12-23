# hotdocs-criterion: sha256:62ea184971090c35dce5cddb31953ffb1e399375b6ad0e590c930eac0497876e
"""AC-LINT-051: shared blocks need a valid, unique name and a Tested by line
naming a component that implements their document (R-LINT-039)."""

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


LOADER = "specs/architecture/loader.md"
OTHER = "specs/architecture/other.md"


def arch_doc(doc_id, title, tested_by):
    # Lines 1-6 frontmatter, 7 opening fence, 8 code, 9 closing fence,
    # 10 the Tested by line.
    return (
        '---\n'
        'id: ' + doc_id + '\n'
        'title: ' + title + '\n'
        'status: draft\n'
        'owners: [team-a]\n'
        '---\n'
        '```python shared=finder\n'
        'x = 1\n'
        '```\n'
        'Tested by: ' + tested_by + '\n'
    )


def library_implementing(*docs):
    return (
        CLEAN_CORPUS['specs/components/foo/interface/library.md']
        + '\n'
        + 'Implements: '
        + ', '.join('`' + d + '`' for d in docs)
        + '\n'
    )


def lint_findings(repo_root):
    report = spec_linter.lint(None, repo_root)
    return list(field(report, "findings"))


def rule_039(findings):
    return [f for f in findings if field(f, "rule_id") == "R-LINT-039"]


def test_shared_block_tested_by_implementing_component_is_clean(tmp_path):
    write_corpus(tmp_path, {
        LOADER: arch_doc("arch-loader", "Loader", "comp-foo"),
        'specs/components/foo/interface/library.md': library_implementing(LOADER),
    })
    lines = (tmp_path / LOADER).read_text(encoding="utf-8").splitlines()
    assert lines[8] == "```"
    assert lines[9] == "Tested by: comp-foo"

    assert rule_039(lint_findings(tmp_path)) == []


def test_tested_by_component_not_implementing_document_fails(tmp_path):
    write_corpus(tmp_path, {
        LOADER: arch_doc("arch-loader", "Loader", "comp-bar"),
        'specs/components/foo/interface/library.md': library_implementing(LOADER),
    })

    found = rule_039(lint_findings(tmp_path))
    assert len(found) == 1, found
    finding = found[0]
    assert field(finding, "severity") == "fail"
    assert field(finding, "file") == LOADER
    assert field(finding, "line") == 7
    assert "shared block finder: needs a Tested by line" in field(finding, "message")


def test_shared_block_name_used_twice_fails(tmp_path):
    write_corpus(tmp_path, {
        LOADER: arch_doc("arch-loader", "Loader", "comp-foo"),
        OTHER: arch_doc("arch-other", "Other", "comp-foo"),
        'specs/components/foo/interface/library.md': library_implementing(LOADER, OTHER),
    })

    found = rule_039(lint_findings(tmp_path))
    assert any("name used twice" in field(f, "message") for f in found), found
    for f in found:
        if "name used twice" in field(f, "message"):
            assert field(f, "severity") == "fail"