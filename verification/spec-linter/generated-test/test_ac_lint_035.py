# hotdocs-criterion: sha256:49ab6a38349b4909c556b36e44159073e3d013b00161dd3ac76a47a1738f459e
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
    base = 'specs/components/' + slug + '/'
    rid = 'R-' + upper + '-001'
    acid = 'AC-' + upper + '-001'
    return {
        base + 'component.md': (
            '---\n'
            'id: comp-' + slug + '\n'
            'title: ' + upper + ' component\n'
            'status: draft\n'
            'owners: [team-a]\n'
            'depends_on: [' + missing_dep + ']\n'
            'sealed: true\n'
            'source_path: legacy/' + slug + '/\n'
            '---\n'
            '\n'
            '# ' + upper + ' component\n'
            '\n'
            '## Purpose\n'
            '\n'
            'Makes a thing.\n'
            '\n'
            '## Scope\n'
            '\n'
            '**In scope:** making a thing. **Out of scope:** everything else.\n'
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
        base + 'requirements/' + rid + '.md': (
            '# ' + rid + '\n'
            '\n'
            '**' + rid + '** — `make_' + slug + '()` MUST return the string `"' + slug + '"`.\n'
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
            '# ' + upper + ' — Non-Functional Constraints\n'
            '\n'
            '- **Pure.** No I/O.\n'
        ),
    }


def norm(file_value):
    return str(file_value).replace('\\', '/')


def build(tmp_path, monkeypatch):
    repo_root = tmp_path / 'repo'
    repo_root.mkdir()
    changes = {}
    changes.update(component_files('a', 'A', 'comp-does-not-exist-a'))
    changes.update(component_files('b', 'B', 'comp-does-not-exist-b'))
    write_corpus(repo_root, changes)
    # Relative paths in `paths` resolve the same whether read against
    # repo_root or the working directory.
    monkeypatch.chdir(repo_root)
    return repo_root


def test_lint_scoped_to_directory_a(tmp_path, monkeypatch):
    repo_root = build(tmp_path, monkeypatch)
    report = spec_linter.lint([Path('specs/components/a')], repo_root)
    findings = list(field(report, 'findings'))
    assert findings, 'expected at least the R-LINT-003 finding for a'
    for f in findings:
        assert norm(field(f, 'file')).startswith('specs/components/a/'), (
            'finding outside specs/components/a/: ' + repr(f))
    assert any(
        field(f, 'rule_id') == 'R-LINT-003'
        and norm(field(f, 'file')) == 'specs/components/a/component.md'
        for f in findings
    ), 'no R-LINT-003 finding for a/component.md among ' + repr(findings)


def test_lint_scoped_to_file_b(tmp_path, monkeypatch):
    repo_root = build(tmp_path, monkeypatch)
    report = spec_linter.lint(
        [Path('specs/components/b/component.md')], repo_root)
    findings = list(field(report, 'findings'))
    assert findings, 'expected at least the R-LINT-003 finding for b'
    for f in findings:
        assert norm(field(f, 'file')) == 'specs/components/b/component.md', (
            'finding outside b/component.md: ' + repr(f))
    assert any(field(f, 'rule_id') == 'R-LINT-003' for f in findings), (
        'no R-LINT-003 finding among ' + repr(findings))