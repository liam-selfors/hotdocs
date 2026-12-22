# hotdocs-criterion: sha256:332920e21b26427717c54422825336dc51e49b4834524c9548af8048bf8f290a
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


def component_files(slug, upper, missing_dep):
    root = 'specs/components/' + slug + '/'
    req_id = 'R-' + upper + '-001'
    ac_id = 'AC-' + upper + '-001'
    return {
        root + 'component.md': (
            '---\n'
            'id: comp-' + slug + '\n'
            'title: Component ' + upper + '\n'
            'status: draft\n'
            'owners: [team-a]\n'
            'depends_on: [' + missing_dep + ']\n'
            'sealed: true\n'
            'source_path: legacy/' + slug + '/\n'
            '---\n'
            '\n'
            '# Component ' + upper + '\n'
            '\n'
            '## Purpose\n'
            '\n'
            'Does a thing.\n'
            '\n'
            '## Scope\n'
            '\n'
            '**In scope:** the thing. **Out of scope:** everything else.\n'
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
        root + 'requirements/' + req_id + '.md': (
            '# ' + req_id + '\n'
            '\n'
            '**' + req_id + '** — `thing()` MUST return the string `"x"`.\n'
        ),
        root + 'interface/library.md': (
            '# Library\n'
            '\n'
            '```\n'
            'thing() -> str\n'
            '```\n'
        ),
        root + 'acceptance/' + ac_id + '.md': (
            '# ' + ac_id + '\n'
            '\n'
            'Covers: ' + req_id + '\n'
            'Kind: generated-test\n'
            '\n'
            '```gherkin\n'
            'Given nothing\n'
            'When thing() is called\n'
            'Then the result is "x"\n'
            '```\n'
        ),
        root + 'constraints.md': (
            '# Component ' + upper + ' — Non-Functional Constraints\n'
            '\n'
            '- **Pure.** No I/O.\n'
        ),
    }


def build(repo_root):
    changes = {}
    changes.update(component_files('a', 'A', 'comp-does-not-exist-a'))
    changes.update(component_files('b', 'B', 'comp-does-not-exist-b'))
    write_corpus(repo_root, changes)


def norm(value):
    return str(value).replace('\\', '/')


def test_lint_directory_path_limits_findings_to_directory(tmp_path, monkeypatch):
    repo_root = tmp_path
    build(repo_root)
    monkeypatch.chdir(repo_root)

    report = spec_linter.lint([Path("specs/components/a")], repo_root)
    findings = list(field(report, "findings"))

    assert findings, "expected at least one finding"
    for f in findings:
        assert norm(field(f, "file")).startswith("specs/components/a/"), (
            "finding outside specs/components/a/: %r" % (f,)
        )
    assert any(
        field(f, "rule_id") == "R-LINT-003"
        and norm(field(f, "file")) == "specs/components/a/component.md"
        for f in findings
    ), findings


def test_lint_file_path_limits_findings_to_file(tmp_path, monkeypatch):
    repo_root = tmp_path
    build(repo_root)
    monkeypatch.chdir(repo_root)

    report = spec_linter.lint([Path("specs/components/b/component.md")], repo_root)
    findings = list(field(report, "findings"))

    assert findings, "expected at least one finding"
    for f in findings:
        assert norm(field(f, "file")) == "specs/components/b/component.md", (
            "finding outside specs/components/b/component.md: %r" % (f,)
        )
    assert any(field(f, "rule_id") == "R-LINT-003" for f in findings), findings