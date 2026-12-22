# hotdocs-criterion: sha256:945f2aea5134e5ceb06727b0336cb7152363b991d45cfdfa86ea89479cd7bc27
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


def _load_spec_linter():
    gen = next(p for p in Path(spec_linter.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = module
    spec.loader.exec_module(module)
    return module


def arch_doc(doc_id, depends_on):
    return (
        '---\n'
        'id: ' + doc_id + '\n'
        'title: Architecture ' + doc_id + '\n'
        'status: draft\n'
        'owners: [team-a]\n'
        'depends_on: [' + ', '.join(depends_on) + ']\n'
        '---\n'
        '\n'
        '# Architecture ' + doc_id + '\n'
        '\n'
        'An architecture document.\n'
    )


def _lint_004(report):
    return [f for f in field(report, "findings") if field(f, "rule_id") == "R-LINT-004"]


def test_cycle_between_arch_a_and_arch_b_reported_once_without_arch_c(tmp_path):
    repo_root = tmp_path
    write_corpus(repo_root, {
        'specs/architecture/arch-a.md': arch_doc('arch-a', ['arch-b']),
        'specs/architecture/arch-b.md': arch_doc('arch-b', ['arch-a']),
        'specs/architecture/arch-c.md': arch_doc('arch-c', ['arch-a']),
    })
    linter = _load_spec_linter()
    report = linter.lint(None, repo_root)

    findings = [
        f for f in _lint_004(report)
        if field(f, "severity") == "fail"
        and str(field(f, "file")).replace("\\", "/").startswith("specs/architecture/")
    ]
    assert len(findings) == 1, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(report, "findings")
    ]
    message = field(findings[0], "message")
    assert "arch-a" in message
    assert "arch-b" in message
    assert "arch-c" not in message


def test_no_cycle_gives_no_r_lint_004_finding(tmp_path):
    repo_root = tmp_path
    write_corpus(repo_root, {
        'specs/architecture/arch-a.md': arch_doc('arch-a', []),
        'specs/architecture/arch-c.md': arch_doc('arch-c', ['arch-a']),
    })
    linter = _load_spec_linter()
    report = linter.lint(None, repo_root)

    assert _lint_004(report) == []