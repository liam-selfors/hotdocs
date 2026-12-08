# hotdocs-criterion: sha256:1e5eed6cc0e46201302dfc4a367d9ca06a73821978f6874f2520d8ba16738bd7
"""AC-LINT-039: R-LINT-034 checks of a component's `assets` frontmatter."""

import importlib.util
import sys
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


WEB_COMPONENT = 'specs/components/web/component.md'
DEFINITION = 'specs/architecture/asset-kind-demo.md'

SECTIONS = [
    'Layout',
    'Environment',
    'Surface',
    'Running criteria',
    'Strength check',
    'Test author guidance',
    'Generator guidance',
]


def definition_text():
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
        '\n'
    )
    for name in SECTIONS:
        text += '## ' + name + '\n' + '\n' + 'Text for ' + name + '.\n' + '\n'
    return text


def web_component_text(assets_line):
    return (
        '---\n'
        'id: comp-web\n'
        'title: Web\n'
        'status: draft\n'
        'owners: [team-a]\n'
        'depends_on: [comp-kind-demo]\n'
        'sealed: true\n'
        'source_path: legacy/web/\n'
        + assets_line + '\n'
        '---\n'
        '\n'
        '# Web\n'
        '\n'
        '## Purpose\n'
        '\n'
        'Serves a web page.\n'
        '\n'
        '## Scope\n'
        '\n'
        '**In scope:** the page. **Out of scope:** everything else.\n'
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


def web_files(assets_line):
    return {
        WEB_COMPONENT: web_component_text(assets_line),
        'specs/components/web/requirements/R-WEB-001.md': (
            '# R-WEB-001\n'
            '\n'
            '**R-WEB-001** — The page MUST load.\n'
        ),
        'specs/components/web/acceptance/AC-WEB-001.md': (
            '# AC-WEB-001\n'
            '\n'
            'Covers: R-WEB-001\n'
            'Kind: generated-test\n'
            '\n'
            '```gherkin\n'
            'Given nothing\n'
            'When the page is loaded\n'
            'Then it shows\n'
            '```\n'
        ),
        'specs/components/web/constraints.md': (
            '# Web — Non-Functional Constraints\n'
            '\n'
            '- **Fast.** Loads quickly.\n'
        ),
        DEFINITION: definition_text(),
    }


def assets_line_number(assets_line):
    lines = web_component_text(assets_line).splitlines()
    return lines.index(assets_line) + 1


def lint_034(repo_root):
    report = spec_linter.lint(None, repo_root)
    return [f for f in field(report, 'findings') if field(f, 'rule_id') == 'R-LINT-034']


def test_valid_asset_has_no_finding(tmp_path):
    write_corpus(tmp_path, web_files('assets: [demo:static/app.js]'))
    assert lint_034(tmp_path) == []


def test_invalid_entries_reported_in_order(tmp_path):
    assets_line = (
        'assets: [demo, Demo:a.js, demo:/abs.js, demo:a\\b.js, '
        'demo:x/../y.js, demo:static/m.py, python:pkg]'
    )
    write_corpus(tmp_path, web_files(assets_line))
    findings = lint_034(tmp_path)

    expected = [
        "asset 'demo' is not <kind>:<path>",
        "asset 'Demo:a.js' is not <kind>:<path>",
        "asset 'demo:/abs.js': path must be relative with / separators",
        "asset 'demo:a\\b.js': path must be relative with / separators",
        "asset 'demo:x/../y.js': path contains ..",
        "asset 'demo:static/m.py': path ends in .py",
        "asset 'python:pkg': python is never declared",
    ]
    assert [field(f, 'message') for f in findings] == expected
    line = assets_line_number(assets_line)
    for f in findings:
        assert field(f, 'severity') == 'fail'
        assert field(f, 'file') == WEB_COMPONENT
        assert field(f, 'line') == line


def test_assets_not_a_list(tmp_path):
    assets_line = 'assets: demo:static/app.js'
    write_corpus(tmp_path, web_files(assets_line))
    findings = lint_034(tmp_path)

    assert [field(f, 'message') for f in findings] == [
        'assets must be a list of <kind>:<path> strings'
    ]
    f = findings[0]
    assert field(f, 'severity') == 'fail'
    assert field(f, 'file') == WEB_COMPONENT
    assert field(f, 'line') == assets_line_number(assets_line)