# hotdocs-criterion: sha256:af9056b3756fc0335120e9110e012b1415de4f6593375a060cc37ef4a9b1ab13
from pathlib import Path

import spec_linter


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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


def component_files(slug, upper, missing):
    root = 'specs/components/' + slug + '/'
    return {
        root + 'component.md': (
            '---\n'
            'id: comp-' + slug + '\n'
            'title: Component ' + upper + '\n'
            'status: draft\n'
            'owners: [team-a]\n'
            'depends_on: [' + missing + ']\n'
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
            '**In scope:** a thing. **Out of scope:** everything else.\n'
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
        root + 'requirements/R-' + upper + '-001.md': (
            '# R-' + upper + '-001\n'
            '\n'
            '**R-' + upper + '-001** — `thing()` MUST return `1`.\n'
        ),
        root + 'interface/library.md': (
            '# Library\n'
            '\n'
            '```\n'
            'thing() -> int\n'
            '```\n'
        ),
        root + 'acceptance/AC-' + upper + '-001.md': (
            '# AC-' + upper + '-001\n'
            '\n'
            'Covers: R-' + upper + '-001\n'
            'Kind: generated-test\n'
            '\n'
            '```gherkin\n'
            'Given nothing\n'
            'When thing() is called\n'
            'Then the result is 1\n'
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


def findings_of(report):
    return list(field(report, 'findings'))


def test_lint_directory_path_limits_findings_to_component_a(tmp_path, monkeypatch):
    repo_root = tmp_path
    build(repo_root)
    monkeypatch.chdir(repo_root)

    report = spec_linter.lint([Path("specs/components/a")], repo_root)
    findings = findings_of(report)

    assert findings, "expected at least one finding"
    for f in findings:
        file = str(field(f, 'file')).replace('\\', '/')
        assert file.startswith('specs/components/a/'), (file, findings)

    assert any(
        field(f, 'rule_id') == 'R-LINT-003'
        and str(field(f, 'file')).replace('\\', '/') == 'specs/components/a/component.md'
        for f in findings
    ), findings


def test_lint_file_path_limits_findings_to_that_file(tmp_path, monkeypatch):
    repo_root = tmp_path
    build(repo_root)
    monkeypatch.chdir(repo_root)

    report = spec_linter.lint([Path("specs/components/b/component.md")], repo_root)
    findings = findings_of(report)

    assert findings, "expected at least one finding"
    for f in findings:
        file = str(field(f, 'file')).replace('\\', '/')
        assert file == 'specs/components/b/component.md', (file, findings)

    assert any(field(f, 'rule_id') == 'R-LINT-003' for f in findings), findings