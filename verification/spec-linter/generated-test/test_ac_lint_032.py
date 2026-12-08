# hotdocs-criterion: sha256:ec22718a416fc4d5184aa8ca0fc719a067fa240a60f6b422b48e3937e55a39b4
"""AC-LINT-032: a project's component that shadows a tool component (R-LINT-032)."""

import re
from pathlib import Path

import pytest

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


def tool_root():
    gen = next(p for p in Path(spec_linter.__file__).resolve().parents
               if p.name == "gen")
    return gen.parent


def shadow_slug():
    # The criterion's slug; fall back to the linter's own directory, which
    # certainly exists directly under the tool's gen/.
    gen = tool_root() / "gen"
    if (gen / "cache-manager").is_dir():
        return "cache-manager"
    return "spec-linter"


def component_files(slug):
    comp = slug
    return {
        'specs/components/' + comp + '/component.md': (
            '---\n'
            'id: comp-' + comp + '\n'
            'title: Shadowing component\n'
            'status: draft\n'
            'owners: [team-a]\n'
            'depends_on: []\n'
            'realizes: [P-FOO]\n'
            'sealed: false\n'
            '---\n'
            '\n'
            '# Shadowing component\n'
            '\n'
            '## Purpose\n'
            '\n'
            'Manages a cache.\n'
            '\n'
            '## Scope\n'
            '\n'
            '**In scope:** caching. **Out of scope:** everything else.\n'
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
        'specs/components/' + comp + '/requirements/R-SHADOW-001.md': (
            '# R-SHADOW-001\n'
            '\n'
            '**R-SHADOW-001** — `get()` MUST return `None` for a missing key.\n'
        ),
        'specs/components/' + comp + '/interface/library.md': (
            '# Library\n'
            '\n'
            '```\n'
            'get(key: str) -> str | None\n'
            '```\n'
        ),
        'specs/components/' + comp + '/acceptance/AC-SHADOW-001.md': (
            '# AC-SHADOW-001\n'
            '\n'
            'Covers: R-SHADOW-001\n'
            'Kind: generated-test\n'
            '\n'
            '```gherkin\n'
            'Given an empty cache\n'
            'When get("k") is called\n'
            'Then the result is None\n'
            '```\n'
        ),
        'specs/components/' + comp + '/constraints.md': (
            '# Non-Functional Constraints\n'
            '\n'
            '- **Pure.** No I/O.\n'
        ),
    }


def lint032(repo_root):
    report = spec_linter.lint(None, repo_root)
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-032"]


def names_foo(finding):
    file = str(field(finding, "file") or "")
    message = str(field(finding, "message") or "")
    return ("specs/components/foo/" in file
            or re.search(r"(?<![\w-])(comp-)?foo(?![\w-])", message) is not None)


def test_project_component_shadowing_tool_component_fails(tmp_path):
    slug = shadow_slug()
    assert (tool_root() / "gen" / slug).is_dir()
    assert not (tool_root() / "gen" / "foo").is_dir()

    write_corpus(tmp_path, component_files(slug))
    (tmp_path / ".hotdocs-tool.json").write_text("{}\n", encoding="utf-8")

    findings = lint032(tmp_path)

    shadow = [f for f in findings if slug in str(field(f, "message"))]
    assert shadow, findings
    for f in shadow:
        assert field(f, "severity") == "fail"
    assert not [f for f in findings if names_foo(f)], findings
    for f in findings:
        assert slug in str(field(f, "message"))


def test_without_marker_file_no_finding(tmp_path):
    slug = shadow_slug()
    write_corpus(tmp_path, component_files(slug))
    assert not (tmp_path / ".hotdocs-tool.json").exists()

    assert lint032(tmp_path) == []


def test_tool_own_repository_no_finding():
    root = tool_root()
    if not (root / "specs").is_dir():
        pytest.skip("tool repository has no specs/ tree to lint")
    assert lint032(root) == []