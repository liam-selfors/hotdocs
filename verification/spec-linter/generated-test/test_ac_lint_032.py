# hotdocs-criterion: sha256:60224be697cd590ad66dfcafed93b137a96b9fdb42ea5fcd977c08c3533ec018
"""AC-LINT-032: a hotdocs-init project's component whose slug is also a
directory directly under the tool root's gen/ gets an R-LINT-032 fail
finding naming that slug; nothing is reported without .hotdocs-tool.json
or on the tool's own repository."""

import importlib.util
import re
import sys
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


def _tool_gen():
    for p in Path(spec_linter.__file__).resolve().parents:
        if p.name == "gen":
            return p
    return None


def _load_linter():
    gen = _tool_gen()
    if gen is None:
        return spec_linter
    base = gen / "spec-linter"
    if (base / "spec_linter.py").is_file():
        path = base / "spec_linter.py"
    elif (base / "spec_linter" / "__init__.py").is_file():
        path = base / "spec_linter" / "__init__.py"
    else:
        return spec_linter
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def linter():
    return _load_linter()


@pytest.fixture
def tool_gen():
    gen = _tool_gen()
    if gen is None:
        pytest.skip("spec_linter is not under a gen/ directory")
    return gen


def _shadow_slug(tool_gen):
    # The criterion's shadowing slug is "cache-manager"; it must be a
    # directory directly under the tool root's gen/. Fall back to the
    # linter's own slug, which certainly is, if this tool has none.
    if (tool_gen / "cache-manager").is_dir():
        return "cache-manager"
    return "spec-linter"


def _shadow_component_files(slug):
    module = slug.replace("-", "_")
    return {
        'specs/components/' + slug + '/component.md': (
            CLEAN_CORPUS['specs/components/foo/component.md']
            .replace('id: comp-foo\n', 'id: comp-' + slug + '\n')
            .replace('title: Foo\n', 'title: Shadow\n')
        ),
        'specs/components/' + slug + '/requirements/R-SHADOW-001.md': (
            '# R-SHADOW-001\n'
            '\n'
            '**R-SHADOW-001** — `make_shadow()` MUST return the string `"shadow"`.\n'
        ),
        'specs/components/' + slug + '/interface/library.md': (
            '# Library\n'
            '\n'
            'One module file, `' + module + '.py`.\n'
            '\n'
            '```\n'
            'make_shadow() -> str\n'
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
            'When make_shadow() is called\n'
            'Then the result is "shadow"\n'
            '```\n'
        ),
        'specs/components/' + slug + '/constraints.md': (
            '# Shadow — Non-Functional Constraints\n'
            '\n'
            '- **Pure.** No I/O.\n'
        ),
    }


def _r032(report):
    return [f for f in field(report, "findings") if field(f, "rule_id") == "R-LINT-032"]


def _build_project(repo_root, slug, with_tool_marker):
    write_corpus(repo_root, _shadow_component_files(slug))
    if with_tool_marker:
        (repo_root / ".hotdocs-tool.json").write_text("{}\n", encoding="utf-8")


def test_shadowing_component_gets_fail_and_other_none(tmp_path, linter, tool_gen):
    assert not (tool_gen / "foo").exists(), "tool must not have a gen/foo for this test"
    slug = _shadow_slug(tool_gen)
    repo_root = tmp_path / "project"
    repo_root.mkdir()
    _build_project(repo_root, slug, with_tool_marker=True)

    report = linter.lint(None, repo_root)
    found = _r032(report)

    assert found, "expected an R-LINT-032 finding for " + repr(slug)
    for f in found:
        assert field(f, "severity") == "fail"
    assert any(slug in str(field(f, "message")) for f in found), \
        "no R-LINT-032 finding names " + repr(slug)

    for f in found:
        assert "components/foo/" not in str(field(f, "file"))
        assert not re.search(r"(?<![\w-])(comp-)?foo(?![\w-])", str(field(f, "message")))

    assert field(report, "hard_failures") >= 1


def test_no_finding_without_tool_marker(tmp_path, linter, tool_gen):
    slug = _shadow_slug(tool_gen)
    repo_root = tmp_path / "project"
    repo_root.mkdir()
    _build_project(repo_root, slug, with_tool_marker=False)

    report = linter.lint(None, repo_root)
    assert _r032(report) == []


def test_no_finding_on_tool_own_repository(linter, tool_gen):
    tool_root = tool_gen.parent
    if not (tool_root / "specs").is_dir():
        pytest.skip("tool root has no specs/ tree")
    if (tool_root / ".hotdocs-tool.json").exists():
        pytest.skip("tool root carries a .hotdocs-tool.json")
    report = linter.lint(None, tool_root)
    assert _r032(report) == []