# hotdocs-criterion: sha256:7925501ac0f66750eea3f42620cba25d2febfb8345a9ae3d4070e39b89884fdf
import dataclasses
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


COMPONENT_MD = 'specs/components/foo/component.md'

PURPOSE_160 = " ".join(["foo"] * 159) + " foo."


def _broken_component_md():
    text = CLEAN_CORPUS[COMPONENT_MD]
    text = text.replace(
        '## Purpose\n\nMakes a foo.\n\n## Scope\n',
        '## Purpose\n\n'
        + PURPOSE_160
        + '\n\n## Rationale\n\nChosen as recorded in D9999.\n\n## Scope\n',
    )
    assert PURPOSE_160 in text
    assert 'D9999' in text
    return text


def _build(repo_root):
    write_corpus(repo_root, {COMPONENT_MD: _broken_component_md()})


def test_lint_includes_citation_and_size_findings(tmp_path):
    repo_root = tmp_path
    _build(repo_root)
    assert len(PURPOSE_160.split()) == 160
    assert not (repo_root / "specs" / "decisions" / "D9999.md").exists()

    report = spec_linter.lint(None, repo_root)
    findings = list(field(report, "findings"))

    cite = [f for f in findings if field(f, "rule_id") == "R-CITE-001"]
    size = [f for f in findings if field(f, "rule_id") == "R-SIZE-004"]

    assert len(cite) == 1, findings
    assert len(size) == 1, findings

    for f in (cite[0], size[0]):
        assert not isinstance(f, dict)
        assert dataclasses.is_dataclass(f)
        assert type(f).__name__ == "Finding"
        assert field(f, "severity") == "fail"
        assert field(f, "file") == COMPONENT_MD

    assert field(report, "hard_failures") == 2


def test_load_corpus_from_module_returns_corpus_with_component(tmp_path):
    repo_root = tmp_path
    _build(repo_root)

    corpus = spec_linter.load_corpus(repo_root)
    try:
        assert type(corpus).__name__ == "Corpus"
        components = field(corpus, "components")
        assert "foo" in components
        root = field(components["foo"], "root")
        assert root is not None
        assert field(root, "rel_path") == COMPONENT_MD
    finally:
        graph = getattr(corpus, "graph", None)
        if graph is not None and hasattr(graph, "close"):
            try:
                graph.close()
            except Exception:
                pass