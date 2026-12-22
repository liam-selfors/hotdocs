# hotdocs-criterion: sha256:0cdc5f0c100bbf22e690212a49fad2ecaf2c0155ee8c37c613d006e5b7c85834
"""AC-LINT-039: R-LINT-034 asset entry and asset-kind definition checks."""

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


WEB_COMPONENT = "specs/components/web/component.md"

SECTIONS = [
    "Layout",
    "Environment",
    "Surface",
    "Running criteria",
    "Strength check",
    "Test author guidance",
    "Generator guidance",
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
    )
    for name in SECTIONS:
        text += '\n## ' + name + '\n\nSome text about ' + name.lower() + '.\n'
    return text


def component_text(cid, title, assets_line, depends_on):
    lines = [
        '---',
        'id: ' + cid,
        'title: ' + title,
        'status: draft',
        'owners: [team-a]',
        'depends_on: ' + depends_on,
        'sealed: true',
        'source_path: legacy/' + title.lower() + '/',
    ]
    if assets_line is not None:
        lines.append(assets_line)
    lines += [
        '---',
        '',
        '# ' + title,
        '',
        '## Purpose',
        '',
        'Does ' + title.lower() + ' things.',
        '',
        '## Scope',
        '',
        '**In scope:** its things. **Out of scope:** everything else.',
        '',
        '## Definitions',
        '',
        'No deltas from `specs/glossary.md`.',
        '',
        '## Behavior',
        '',
        'See `requirements/`.',
        '',
        '## Interfaces',
        '',
        'See `interface/`.',
        '',
        '## Data',
        '',
        'None.',
        '',
        '## Acceptance criteria',
        '',
        'See `acceptance/`.',
        '',
        '## Non-functional constraints',
        '',
        'See `constraints.md`.',
        '',
        '## Open questions',
        '',
        'None.',
        '',
        '## Change log',
        '',
        '- Initial draft.',
    ]
    return '\n'.join(lines) + '\n'


def unit_files(slug, prefix):
    rid = 'R-' + prefix + '-001'
    aid = 'AC-' + prefix + '-001'
    return {
        'specs/components/' + slug + '/requirements/' + rid + '.md': (
            '# ' + rid + '\n'
            '\n'
            '**' + rid + '** — `run()` MUST return `1`.\n'
        ),
        'specs/components/' + slug + '/acceptance/' + aid + '.md': (
            '# ' + aid + '\n'
            '\n'
            'Covers: ' + rid + '\n'
            'Kind: generated-test\n'
            '\n'
            '```gherkin\n'
            'Given nothing\n'
            'When run() is called\n'
            'Then the result is 1\n'
            '```\n'
        ),
        'specs/components/' + slug + '/constraints.md': (
            '# ' + slug + ' — Non-Functional Constraints\n'
            '\n'
            '- **Pure.** No I/O.\n'
        ),
    }


def build(repo_root, assets_line):
    changes = {}
    changes['specs/architecture/asset-kind-demo.md'] = definition_text()
    changes['specs/components/kind-demo/component.md'] = component_text(
        'comp-kind-demo', 'KindDemo', None, '[]')
    changes.update(unit_files('kind-demo', 'KDEMO'))
    web = component_text('comp-web', 'Web', assets_line, '[comp-kind-demo]')
    changes[WEB_COMPONENT] = web
    changes.update(unit_files('web', 'WEB'))
    write_corpus(repo_root, changes)
    assets_lineno = None
    for i, line in enumerate(web.splitlines(), start=1):
        if line.startswith('assets:'):
            assets_lineno = i
            break
    return assets_lineno


def lint034(repo_root):
    report = spec_linter.lint(None, repo_root)
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-034"]


def test_valid_asset_has_no_finding(tmp_path):
    repo_root = Path(tmp_path)
    build(repo_root, 'assets: [demo:static/app.js]')
    assert lint034(repo_root) == []


def test_invalid_entries_each_reported_in_order(tmp_path):
    repo_root = Path(tmp_path)
    line = build(
        repo_root,
        'assets: [demo, Demo:a.js, demo:/abs.js, demo:a\\b.js, '
        'demo:x/../y.js, demo:static/m.py, python:pkg]',
    )
    findings = lint034(repo_root)
    expected = [
        "asset 'demo' is not <kind>:<path>",
        "asset 'Demo:a.js' is not <kind>:<path>",
        "asset 'demo:/abs.js': path must be relative with / separators",
        "asset 'demo:a\\b.js': path must be relative with / separators",
        "asset 'demo:x/../y.js': path contains ..",
        "asset 'demo:static/m.py': path ends in .py",
        "asset 'python:pkg': python is never declared",
    ]
    assert [field(f, "message") for f in findings] == expected
    for f in findings:
        assert field(f, "file") == WEB_COMPONENT
        assert field(f, "severity") == "fail"
        assert field(f, "line") == line


def test_assets_not_a_list(tmp_path):
    repo_root = Path(tmp_path)
    line = build(repo_root, 'assets: demo:static/app.js')
    findings = lint034(repo_root)
    assert [field(f, "message") for f in findings] == [
        "assets must be a list of <kind>:<path> strings"
    ]
    f = findings[0]
    assert field(f, "file") == WEB_COMPONENT
    assert field(f, "severity") == "fail"
    assert field(f, "line") == line