# hotdocs-criterion: sha256:adf2e361bc9b281882a59c1d62ae6cd4f6adf777e957fe6d7e34812cfb3d3a3e
import json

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


ONE_WARN_EDIT = {
    'specs/components/foo/interface/cli.md': (
        '# CLI\n'
        '\n'
        '```\n'
        'foo [--bar]\n'
        '```\n'
    ),
}

ONE_FAIL_EDIT = {
    'specs/components/foo/acceptance/AC-FOO-001.md': (
        '# AC-FOO-001\n'
        '\n'
        'Covers: R-FOO-001\n'
        '\n'
        '```gherkin\n'
        'Given nothing\n'
        'When make_foo() is called\n'
        'Then the result is "foo"\n'
        '```\n'
    ),
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def run_json(capsys, argv):
    capsys.readouterr()
    code = spec_linter.main(argv)
    out = capsys.readouterr().out
    return code, json.loads(out)


def base_args(repo_root):
    return ["--repo-root=" + str(repo_root), "--format=json"]


def test_clean_corpus_returns_zero_with_no_hard_failures(tmp_path, capsys):
    write_corpus(tmp_path)
    code, report = run_json(capsys, base_args(tmp_path))
    assert code == 0
    assert report["summary"]["hard_failures"] == 0


def test_one_warn_returns_zero_then_one_with_strict(tmp_path, capsys):
    write_corpus(tmp_path, ONE_WARN_EDIT)

    code, report = run_json(capsys, base_args(tmp_path))
    assert code == 0
    assert report["summary"]["hard_failures"] == 0

    code_strict, report_strict = run_json(
        capsys, base_args(tmp_path) + ["--strict"])
    assert code_strict == 1
    assert report_strict["summary"]["hard_failures"] >= 1


def test_one_fail_returns_one_with_one_r_lint_010_finding(tmp_path, capsys):
    write_corpus(tmp_path, ONE_FAIL_EDIT)
    code, report = run_json(capsys, base_args(tmp_path))
    assert code == 1
    lint_010 = [f for f in report["findings"] if f["rule_id"] == "R-LINT-010"]
    assert len(lint_010) == 1
    assert lint_010[0]["severity"] == "fail"


def test_bad_format_is_usage_error(tmp_path, capsys, monkeypatch):
    write_corpus(tmp_path)
    monkeypatch.chdir(tmp_path)
    code = spec_linter.main(["--format=xml"])
    assert code == 2


def test_bad_format_with_repo_root_is_usage_error(tmp_path, capsys):
    write_corpus(tmp_path)
    code = spec_linter.main(["--repo-root=" + str(tmp_path), "--format=xml"])
    assert code == 2