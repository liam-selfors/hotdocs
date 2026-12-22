# hotdocs-criterion: sha256:a734248a533c72038441af87df745b2a67e5057e3b3bf7f2052bbadcbd8e1d38
import json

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


GUARANTEES = 'specs/components/foo/interface/guarantees/'


def test_guarantee_heading_differing_from_filename_stem_fails(tmp_path, capsys):
    write_corpus(tmp_path, {
        GUARANTEES + 'G-FOO-001.md': (
            '# G-FOO-002\n'
            '\n'
            '**G-FOO-002** — `make_foo()` MUST NOT perform any I/O.\n'
        ),
    })

    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, 'findings'))
    matching = [
        f for f in findings
        if field(f, 'rule_id') == 'R-LINT-017' and field(f, 'severity') == 'fail'
    ]
    assert matching, 'expected a fail R-LINT-017 finding, got: ' + repr(findings)

    # The same through the CLI.
    capsys.readouterr()
    code = spec_linter.main(['--format=json', '--repo-root=' + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    assert any(
        f['rule_id'] == 'R-LINT-017' and f['severity'] == 'fail'
        for f in doc['findings']
    ), out


def test_readme_other_types_and_subdirectories_are_ignored(tmp_path):
    prose = '# Notes\n\nThis directory holds a few notes about foo.\n'
    write_corpus(tmp_path, {
        GUARANTEES + 'README.md': prose,
        GUARANTEES + 'notes.txt': prose,
        GUARANTEES + 'old/G-FOO-009.md': prose,
    })

    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, 'findings'))
    offending = [f for f in findings if field(f, 'rule_id') == 'R-LINT-017']
    assert offending == [], repr(offending)