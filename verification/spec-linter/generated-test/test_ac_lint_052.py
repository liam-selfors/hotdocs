# hotdocs-criterion: sha256:87ab78bc835896e14e5418721eba30ae4b3ddc2d5f52a70ad800e8433bab363e
"""AC-LINT-052: R-LINT-040 context_interfaces must name transitive, non-direct dependencies."""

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


TOP_FILE = "specs/components/top/component.md"


def component_files(slug, depends_on, extra_frontmatter_lines=()):
    upper = slug.upper()
    title = slug.capitalize()
    rid = "R-" + upper + "-001"
    acid = "AC-" + upper + "-001"
    base = "specs/components/" + slug + "/"
    component_md = (
        '---\n'
        'id: comp-' + slug + '\n'
        'title: ' + title + '\n'
        'status: draft\n'
        'owners: [team-a]\n'
        'depends_on: [' + ", ".join(depends_on) + ']\n'
        'sealed: true\n'
        'source_path: legacy/' + slug + '/\n'
    )
    for line in extra_frontmatter_lines:
        component_md += line + '\n'
    component_md += (
        '---\n'
        '\n'
        '# ' + title + '\n'
        '\n'
        '## Purpose\n'
        '\n'
        'Makes a ' + slug + '.\n'
        '\n'
        '## Scope\n'
        '\n'
        '**In scope:** making a ' + slug + '. **Out of scope:** everything else.\n'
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
    )
    return {
        base + 'component.md': component_md,
        base + 'requirements/' + rid + '.md': (
            '# ' + rid + '\n'
            '\n'
            '**' + rid + '** — `make_' + slug + '()` MUST return the string `"'
            + slug + '"`.\n'
        ),
        base + 'interface/library.md': (
            '# Library\n'
            '\n'
            'One module file, `' + slug + '.py`.\n'
            '\n'
            '```\n'
            'make_' + slug + '() -> str\n'
            '```\n'
        ),
        base + 'acceptance/' + acid + '.md': (
            '# ' + acid + '\n'
            '\n'
            'Covers: ' + rid + '\n'
            'Kind: generated-test\n'
            '\n'
            '```gherkin\n'
            'Given nothing\n'
            'When make_' + slug + '() is called\n'
            'Then the result is "' + slug + '"\n'
            '```\n'
        ),
        base + 'constraints.md': (
            '# ' + title + ' — Non-Functional Constraints\n'
            '\n'
            '- **Pure.** No I/O.\n'
        ),
    }


def build(repo_root, context_line):
    changes = {}
    changes.update(component_files("low", []))
    changes.update(component_files("mid", ["comp-low"]))
    changes.update(component_files("other", []))
    changes.update(component_files("top", ["comp-mid"], [context_line]))
    write_corpus(repo_root, changes)
    text = changes[TOP_FILE]
    key_line = text.splitlines().index(context_line) + 1
    return key_line


def rule_findings(report, rule_id):
    return [f for f in field(report, "findings") if field(f, "rule_id") == rule_id]


def test_transitive_context_interface_has_no_finding(tmp_path):
    build(tmp_path, "context_interfaces: [comp-low]")
    report = spec_linter.lint(None, tmp_path)
    assert rule_findings(report, "R-LINT-040") == []
    assert field(report, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(report, "findings")
    ]


def test_non_transitive_and_direct_context_interfaces_reported(tmp_path):
    key_line = build(tmp_path, "context_interfaces: [comp-other, comp-mid]")
    report = spec_linter.lint(None, tmp_path)
    found = rule_findings(report, "R-LINT-040")
    assert len(found) == 2, [
        (field(f, "file"), field(f, "message")) for f in found
    ]
    for f in found:
        assert field(f, "file") == TOP_FILE
        assert field(f, "severity") == "fail"
        assert field(f, "line") == key_line
    assert sorted(field(f, "message") for f in found) == sorted([
        "context interface 'comp-other' is not a transitive dependency",
        "context interface 'comp-mid' is already a direct dependency",
    ])