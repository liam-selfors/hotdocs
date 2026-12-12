# hotdocs-criterion: sha256:64cc7e8794b07d4290e98e2929db1cee9b3cdb9de2b5097837364ccbdd361c6c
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


def component_files(slug, depends_on, extra_line=None):
    upper = slug.upper()
    title = slug.capitalize()
    deps = "[" + ", ".join(depends_on) + "]"
    root = (
        '---\n'
        + 'id: comp-' + slug + '\n'
        + 'title: ' + title + '\n'
        + 'status: draft\n'
        + 'owners: [team-a]\n'
        + 'depends_on: ' + deps + '\n'
        + ((extra_line + '\n') if extra_line is not None else '')
        + 'realizes: [P-FOO]\n'
        + 'sealed: false\n'
        + '---\n'
        + '\n'
        + '# ' + title + '\n'
        + '\n'
        + '## Purpose\n'
        + '\n'
        + 'Makes a ' + slug + '.\n'
        + '\n'
        + '## Scope\n'
        + '\n'
        + '**In scope:** making a ' + slug + '. **Out of scope:** everything else.\n'
        + '\n'
        + '## Definitions\n'
        + '\n'
        + 'No deltas from `specs/glossary.md`.\n'
        + '\n'
        + '## Behavior\n'
        + '\n'
        + 'See `requirements/`.\n'
        + '\n'
        + '## Interfaces\n'
        + '\n'
        + 'See `interface/`.\n'
        + '\n'
        + '## Data\n'
        + '\n'
        + 'None.\n'
        + '\n'
        + '## Acceptance criteria\n'
        + '\n'
        + 'See `acceptance/`.\n'
        + '\n'
        + '## Non-functional constraints\n'
        + '\n'
        + 'See `constraints.md`.\n'
        + '\n'
        + '## Open questions\n'
        + '\n'
        + 'None.\n'
        + '\n'
        + '## Change log\n'
        + '\n'
        + '- Initial draft.\n'
    )
    req_id = 'R-' + upper + '-001'
    ac_id = 'AC-' + upper + '-001'
    func = 'make_' + slug
    base = 'specs/components/' + slug + '/'
    return {
        base + 'component.md': root,
        base + 'requirements/' + req_id + '.md': (
            '# ' + req_id + '\n'
            + '\n'
            + '**' + req_id + '** — `' + func + '()` MUST return the string `'
            + repr(slug).replace("'", '"') + '`.\n'
        ),
        base + 'interface/library.md': (
            '# Library\n'
            + '\n'
            + 'One module file, `' + slug + '.py`.\n'
            + '\n'
            + '```\n'
            + func + '() -> str\n'
            + '```\n'
        ),
        base + 'acceptance/' + ac_id + '.md': (
            '# ' + ac_id + '\n'
            + '\n'
            + 'Covers: ' + req_id + '\n'
            + 'Kind: generated-test\n'
            + '\n'
            + '```gherkin\n'
            + 'Given nothing\n'
            + 'When ' + func + '() is called\n'
            + 'Then the result is ' + repr(slug).replace("'", '"') + '\n'
            + '```\n'
        ),
        base + 'constraints.md': (
            '# ' + title + ' — Non-Functional Constraints\n'
            + '\n'
            + '- **Pure.** No I/O.\n'
        ),
    }


def build(repo_root, top_line):
    changes = {}
    changes.update(component_files('low', []))
    changes.update(component_files('mid', ['comp-low']))
    changes.update(component_files('other', []))
    changes.update(component_files('top', ['comp-mid'], extra_line=top_line))
    write_corpus(repo_root, changes)


def lint040(repo_root):
    report = spec_linter.lint(None, repo_root)
    return report, [f for f in field(report, "findings")
                    if field(f, "rule_id") == "R-LINT-040"]


def key_line(repo_root):
    text = (repo_root / TOP_FILE).read_text(encoding="utf-8")
    for i, line in enumerate(text.splitlines(), start=1):
        if line.startswith("context_interfaces:"):
            return i
    raise AssertionError("no context_interfaces line")


def test_precondition_corpus_is_lint_clean(tmp_path):
    build(tmp_path, None)
    report = spec_linter.lint(None, tmp_path)
    assert field(report, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(report, "findings")
    ]


def test_transitive_context_interface_has_no_finding(tmp_path):
    build(tmp_path, "context_interfaces: [comp-low]")
    report, found = lint040(tmp_path)
    assert found == []
    assert field(report, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(report, "findings")
    ]


def test_non_transitive_and_direct_context_interfaces_are_reported(tmp_path):
    build(tmp_path, "context_interfaces: [comp-other, comp-mid]")
    _, found = lint040(tmp_path)
    assert len(found) == 2
    for f in found:
        assert field(f, "file") == TOP_FILE
        assert field(f, "severity") == "fail"
        assert field(f, "line") == key_line(tmp_path)
    assert sorted(field(f, "message") for f in found) == sorted([
        "context interface 'comp-other' is not a transitive dependency",
        "context interface 'comp-mid' is already a direct dependency",
    ])