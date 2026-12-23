# hotdocs-criterion: sha256:0ade5034f026624debbd37a18b86e731431d70d278c4b8b739a53dde05c8b4f5
"""AC-LINT-039: asset declarations in component.md frontmatter (R-LINT-034)."""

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


WEB_PATH = 'specs/components/web/component.md'

SECTIONS = [
    'Layout',
    'Environment',
    'Surface',
    'Running criteria',
    'Strength check',
    'Test author guidance',
    'Generator guidance',
]


def component_body(title, purpose):
    return (
        '\n'
        '# ' + title + '\n'
        '\n'
        '## Purpose\n'
        '\n'
        + purpose + '\n'
        '\n'
        '## Scope\n'
        '\n'
        '**In scope:** this. **Out of scope:** everything else.\n'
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


def web_component(assets_line):
    return (
        '---\n'
        'id: comp-web\n'
        'title: Web\n'
        'status: draft\n'
        'owners: [team-a]\n'
        'depends_on: [comp-kind-demo]\n'
        + assets_line + '\n'
        'sealed: true\n'
        'source_path: legacy/web/\n'
        '---\n'
        + component_body('Web', 'Serves a web page.')
    )


def kind_demo_component():
    return (
        '---\n'
        'id: comp-kind-demo\n'
        'title: Kind demo\n'
        'status: draft\n'
        'owners: [team-a]\n'
        'depends_on: []\n'
        'sealed: true\n'
        'source_path: legacy/kind-demo/\n'
        '---\n'
        + component_body('Kind demo', 'Adapter for the demo asset kind.')
    )


def kind_definition():
    text = (
        '---\n'
        'id: arch-asset-kind-demo\n'
        'title: Asset Kind demo\n'
        'status: draft\n'
        'owners: [team-a]\n'
        'depends_on: []\n'
        '---\n'
        '\n'
        '# Asset Kind demo\n'
    )
    for name in SECTIONS:
        text += '\n## ' + name + '\n\nSome text about ' + name.lower() + '.\n'
    return text


def build(repo_root, assets_line):
    write_corpus(repo_root, {
        WEB_PATH: web_component(assets_line),
        'specs/components/kind-demo/component.md': kind_demo_component(),
        'specs/architecture/asset-kind-demo.md': kind_definition(),
    })


def assets_line_number(repo_root):
    lines = (repo_root / WEB_PATH).read_text(encoding='utf-8').splitlines()
    for i, line in enumerate(lines):
        if line.startswith('assets:'):
            return i + 1
    raise AssertionError('no assets: line')


def lint034(repo_root):
    report = spec_linter.lint(None, repo_root)
    return [f for f in field(report, 'findings')
            if field(f, 'rule_id') == 'R-LINT-034']


def test_valid_asset_has_no_finding(tmp_path):
    build(tmp_path, 'assets: [demo:static/app.js]')
    found = lint034(tmp_path)
    assert found == [], [field(f, 'message') for f in found]


def test_invalid_entries_reported_in_order(tmp_path):
    build(
        tmp_path,
        'assets: [demo, Demo:a.js, demo:/abs.js, demo:a\\b.js, '
        'demo:x/../y.js, demo:static/m.py, python:pkg]',
    )
    found = lint034(tmp_path)
    expected = [
        "asset 'demo' is not <kind>:<path>",
        "asset 'Demo:a.js' is not <kind>:<path>",
        "asset 'demo:/abs.js': path must be relative with / separators",
        "asset 'demo:a\\b.js': path must be relative with / separators",
        "asset 'demo:x/../y.js': path contains ..",
        "asset 'demo:static/m.py': path ends in .py",
        "asset 'python:pkg': python is never declared",
    ]
    web = [f for f in found if field(f, 'file') == WEB_PATH]
    assert [field(f, 'message') for f in web] == expected
    assert len(found) == len(web)
    line = assets_line_number(tmp_path)
    for f in web:
        assert field(f, 'severity') == 'fail'
        assert field(f, 'line') == line


def test_assets_not_a_list(tmp_path):
    build(tmp_path, 'assets: demo:static/app.js')
    found = lint034(tmp_path)
    assert [field(f, 'message') for f in found] == [
        'assets must be a list of <kind>:<path> strings'
    ]
    f = found[0]
    assert field(f, 'severity') == 'fail'
    assert field(f, 'file') == WEB_PATH
    assert field(f, 'line') == assets_line_number(tmp_path)