# hotdocs-criterion: sha256:ad12128e6060a5b6d6f125c15042b74d6dfc0c0ec277e2130fad634eb7fa91f1
"""AC-LINT-032: a project's component that shadows a tool component fails lint.

Covers: R-LINT-032
"""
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


def tool_gen():
    return next(p for p in Path(spec_linter.__file__).resolve().parents
                if p.name == "gen")


def shadow_slug():
    # The criterion names "cache-manager"; the tool's gen/ is the reference.
    # If the tool has no cache-manager, fall back to a slug it certainly has:
    # the linter's own directory.
    gen = tool_gen()
    if (gen / "cache-manager").is_dir():
        return "cache-manager"
    assert (gen / "spec-linter").is_dir()
    return "spec-linter"


def shadow_component(slug):
    return {
        'specs/components/' + slug + '/component.md': (
            '---\n'
            'id: comp-' + slug + '\n'
            'title: Shadow\n'
            'status: draft\n'
            'owners: [team-a]\n'
            'depends_on: []\n'
            'realizes: [P-FOO]\n'
            'sealed: false\n'
            '---\n'
            '\n'
            '# Shadow\n'
            '\n'
            '## Purpose\n'
            '\n'
            'Holds things.\n'
            '\n'
            '## Scope\n'
            '\n'
            '**In scope:** holding. **Out of scope:** everything else.\n'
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
        'specs/components/' + slug + '/requirements/R-SHADOW-001.md': (
            '# R-SHADOW-001\n'
            '\n'
            '**R-SHADOW-001** — `hold()` MUST return the string `"held"`.\n'
        ),
        'specs/components/' + slug + '/interface/library.md': (
            '# Library\n'
            '\n'
            '```\n'
            'hold() -> str\n'
            '```\n'
        ),
        'specs/components/' + slug + '/acceptance/AC-SHADOW-001.md': (
            '# AC-SHADOW-001\n'
            '\n'
            'Covers: R-SHADOW-001\n'
            'Kind: generated-test\n'
            '\n'
            '```gherkin\n'
            'Given nothing\n'
            'When hold() is called\n'
            'Then the result is "held"\n'
            '```\n'
        ),
        'specs/components/' + slug + '/constraints.md': (
            '# Shadow — Non-Functional Constraints\n'
            '\n'
            '- **Pure.** No I/O.\n'
        ),
    }


def lint032(repo_root):
    report = spec_linter.lint(None, repo_root)
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-032"]


def test_project_component_shadowing_tool_fails_and_foo_does_not(tmp_path):
    slug = shadow_slug()
    assert not (tool_gen() / "foo").exists()
    write_corpus(tmp_path, shadow_component(slug))
    (tmp_path / ".hotdocs-tool.json").write_text("{}\n", encoding="utf-8")

    found = lint032(tmp_path)

    assert len(found) == 1, found
    finding = found[0]
    assert field(finding, "severity") == "fail"
    assert slug in field(finding, "message")
    # "foo" gets no R-LINT-032 finding.
    assert not any("specs/components/foo/" in str(field(f, "file"))
                   for f in found)


def test_without_tool_marker_no_finding(tmp_path):
    slug = shadow_slug()
    write_corpus(tmp_path, shadow_component(slug))
    assert not (tmp_path / ".hotdocs-tool.json").exists()

    assert lint032(tmp_path) == []


def test_tool_own_repository_no_finding():
    tool_root = tool_gen().parent
    if not (tool_root / "specs").is_dir():
        pytest.skip("tool root has no specs/ tree to lint")
    assert lint032(tool_root) == []