# hotdocs-criterion: sha256:c14a401ae379ab3a71e62f92aa27b58ab37e245473dfe870f4fd6d81ef71914e
import json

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


ONE_WARN_CHANGES = {
    'specs/components/foo/interface/cli.md': (
        '# CLI\n'
        '\n'
        '```\n'
        'foo [--bar]\n'
        '```\n'
    ),
}

ONE_FAIL_CHANGES = {
    'specs/components/foo/acceptance/AC-FOO-001.md': (
        CLEAN_CORPUS['specs/components/foo/acceptance/AC-FOO-001.md']
        .replace('Kind: generated-test\n', '')
    ),
}


def _args(repo_root):
    return ["--repo-root=" + str(repo_root), "--format=json"]


def test_clean_corpus_json_exit_zero(tmp_path, capsys):
    write_corpus(tmp_path)
    capsys.readouterr()
    code = spec_linter.main(_args(tmp_path))
    out = capsys.readouterr().out
    assert code == 0
    report = json.loads(out)
    assert report["summary"]["hard_failures"] == 0


def test_one_warn_edit_strict_changes_exit(tmp_path, capsys):
    write_corpus(tmp_path, ONE_WARN_CHANGES)
    capsys.readouterr()
    code = spec_linter.main(_args(tmp_path))
    capsys.readouterr()
    assert code == 0
    strict_code = spec_linter.main(_args(tmp_path) + ["--strict"])
    capsys.readouterr()
    assert strict_code == 1


def test_one_fail_edit_reports_r_lint_010(tmp_path, capsys):
    write_corpus(tmp_path, ONE_FAIL_CHANGES)
    capsys.readouterr()
    code = spec_linter.main(_args(tmp_path))
    out = capsys.readouterr().out
    assert code == 1
    report = json.loads(out)
    matching = [f for f in report["findings"] if f["rule_id"] == "R-LINT-010"]
    assert len(matching) == 1


def test_bad_format_is_usage_error(tmp_path, capsys):
    capsys.readouterr()
    code = spec_linter.main(["--format=xml"])
    capsys.readouterr()
    assert code == 2