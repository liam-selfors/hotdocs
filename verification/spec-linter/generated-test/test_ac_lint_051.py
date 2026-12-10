# hotdocs-criterion: sha256:6c178a180c7a6175960f1817da264b85631bd7f7d336300a1edc6f67526b256e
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


LOADER = 'specs/architecture/loader.md'
OTHER = 'specs/architecture/other.md'


def arch_doc(doc_id, title, tested_by):
    # Opening fence on line 7, closing fence on line 9, "Tested by" on line 10.
    return (
        '---\n'
        'id: ' + doc_id + '\n'
        'title: ' + title + '\n'
        'status: draft\n'
        'owners: [team-a]\n'
        '---\n'
        '```python shared=finder\n'
        'def find(): return 1\n'
        '```\n'
        'Tested by: ' + tested_by + '\n'
    )


FOO_LIBRARY_IMPLEMENTING_LOADER = (
    CLEAN_CORPUS['specs/components/foo/interface/library.md']
    + '\n'
    'Implements: `specs/architecture/loader.md`\n'
)


def bar_component_files():
    out = {}
    for rel, text in CLEAN_CORPUS.items():
        if not rel.startswith('specs/components/foo/'):
            continue
        new_rel = (rel.replace('specs/components/foo/', 'specs/components/bar/')
                   .replace('R-FOO-001', 'R-BAR-001')
                   .replace('AC-FOO-001', 'AC-BAR-001'))
        new_text = (text.replace('comp-foo', 'comp-bar')
                    .replace('R-FOO-001', 'R-BAR-001')
                    .replace('AC-FOO-001', 'AC-BAR-001')
                    .replace('foo.py', 'bar.py'))
        out[new_rel] = new_text
    return out


def lint_039(repo_root):
    report = spec_linter.lint(None, repo_root)
    return [f for f in field(report, 'findings')
            if field(f, 'rule_id') == 'R-LINT-039']


def test_tested_by_implementing_component_gives_no_finding(tmp_path):
    write_corpus(tmp_path, {
        LOADER: arch_doc('arch-loader', 'Loader', 'comp-foo'),
        'specs/components/foo/interface/library.md': FOO_LIBRARY_IMPLEMENTING_LOADER,
    })
    found = lint_039(tmp_path)
    assert found == [], [field(f, 'message') for f in found]


def test_tested_by_non_implementing_component_fails(tmp_path):
    changes = {
        LOADER: arch_doc('arch-loader', 'Loader', 'comp-bar'),
        'specs/components/foo/interface/library.md': FOO_LIBRARY_IMPLEMENTING_LOADER,
    }
    changes.update(bar_component_files())
    write_corpus(tmp_path, changes)
    found = lint_039(tmp_path)
    assert len(found) == 1, [field(f, 'message') for f in found]
    f = found[0]
    assert field(f, 'severity') == 'fail'
    assert field(f, 'file') == LOADER
    assert field(f, 'line') == 7
    message = field(f, 'message')
    assert 'shared block finder: needs a Tested by line' in message
    assert 'specs/architecture/loader.md' in message


def test_shared_name_used_twice(tmp_path):
    write_corpus(tmp_path, {
        LOADER: arch_doc('arch-loader', 'Loader', 'comp-foo'),
        OTHER: arch_doc('arch-other', 'Other', 'comp-foo'),
        'specs/components/foo/interface/library.md': FOO_LIBRARY_IMPLEMENTING_LOADER,
    })
    found = lint_039(tmp_path)
    messages = [field(f, 'message') for f in found]
    assert any('name used twice' in m for m in messages), messages
    for f in found:
        if 'name used twice' in field(f, 'message'):
            assert field(f, 'severity') == 'fail'
            assert 'shared block finder: name used twice' in field(f, 'message')