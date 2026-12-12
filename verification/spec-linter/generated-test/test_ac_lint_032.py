# hotdocs-criterion: sha256:fa329c18d5630912797baf40b359f94e6c0e1f919711894d9695ea48ef82678d
"""AC-LINT-032: a hotdocs-init project's component that shadows a tool component fails lint."""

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


def _tool_root():
    gen = next(p for p in Path(spec_linter.__file__).resolve().parents if p.name == "gen")
    return gen.parent


def _shadow_slug():
    """The criterion's "cache-manager" when the tool has it; otherwise a slug
    the tool certainly has (the linter's own), so the test always exercises
    a real shadowing component."""
    gen = _tool_root() / "gen"
    if (gen / "cache-manager").is_dir():
        return "cache-manager"
    return "spec-linter"


PREFIXES = {"cache-manager": "CACHE", "spec-linter": "LINT"}


def _component_files(slug):
    """A second component, the clean corpus's foo copied under another slug."""
    prefix = PREFIXES[slug]
    name = slug.replace("-", " ").title()
    files = {}
    for rel, text in CLEAN_CORPUS.items():
        if not rel.startswith("specs/components/foo/"):
            continue
        new_rel = rel.replace("specs/components/foo/", "specs/components/" + slug + "/")
        new_rel = new_rel.replace("R-FOO-001", "R-" + prefix + "-001")
        new_rel = new_rel.replace("AC-FOO-001", "AC-" + prefix + "-001")
        new_text = text.replace("comp-foo", "comp-" + slug)
        new_text = new_text.replace("R-FOO-001", "R-" + prefix + "-001")
        new_text = new_text.replace("AC-FOO-001", "AC-" + prefix + "-001")
        new_text = new_text.replace("title: Foo\n", "title: " + name + "\n")
        new_text = new_text.replace("# Foo\n", "# " + name + "\n")
        files[new_rel] = new_text
    return files


def _build(repo_root, slug, with_marker):
    write_corpus(repo_root, _component_files(slug))
    if with_marker:
        (repo_root / ".hotdocs-tool.json").write_text("{}\n", encoding="utf-8")


def _lint032(report):
    return [f for f in field(report, "findings") if field(f, "rule_id") == "R-LINT-032"]


def _names(finding, slug):
    text = str(field(finding, "message")) + " " + str(field(finding, "file"))
    return re.search(r"(?<![A-Za-z0-9_-])" + re.escape(slug) + r"(?![A-Za-z0-9_-])", text) is not None


def test_project_component_shadowing_tool_component_fails(tmp_path):
    slug = _shadow_slug()
    gen = _tool_root() / "gen"
    assert (gen / slug).is_dir()
    assert not (gen / "foo").exists()

    _build(tmp_path, slug, with_marker=True)
    report = spec_linter.lint(None, tmp_path)
    found = _lint032(report)

    assert len(found) == 1, [field(f, "message") for f in found]
    finding = found[0]
    assert field(finding, "severity") == "fail"
    assert slug in str(field(finding, "message"))
    assert not any(_names(f, "foo") for f in found)
    assert report.hard_failures >= 1


def test_project_without_marker_has_no_finding(tmp_path):
    slug = _shadow_slug()
    _build(tmp_path, slug, with_marker=False)
    report = spec_linter.lint(None, tmp_path)
    assert _lint032(report) == []


def test_clean_corpus_with_marker_has_no_finding(tmp_path):
    write_corpus(tmp_path)
    (tmp_path / ".hotdocs-tool.json").write_text("{}\n", encoding="utf-8")
    report = spec_linter.lint(None, tmp_path)
    assert _lint032(report) == []


def test_tool_own_repository_has_no_finding():
    root = _tool_root()
    if not (root / "specs").is_dir():
        pytest.skip("the tool's own spec corpus is not present")
    assert not (root / ".hotdocs-tool.json").exists()
    report = spec_linter.lint(None, root)
    assert _lint032(report) == []