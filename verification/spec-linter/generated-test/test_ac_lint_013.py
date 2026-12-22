# hotdocs-criterion: sha256:b22a6b4d1bd4935cec686291f407e960e6aba6abf5b0fbc0d755f3324eb9c999
"""AC-LINT-013: a secret var declaration carrying a default field fails lint (R-LINT-013)."""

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


VAR_REL = "specs/vars/VAR-FOO-TOKEN.md"


def var_text(sensitivity, extra_lines):
    return (
        '---\n'
        'id: VAR-FOO-TOKEN\n'
        'title: Foo token\n'
        'status: draft\n'
        'owners: [team-a]\n'
        '---\n'
        '\n'
        '# Foo token\n'
        '\n'
        '- name: VAR-FOO-TOKEN\n'
        '- required\n'
        '- type: secret-ref\n'
        '- description: The token foo uses to authenticate.\n'
        '- sensitivity: ' + sensitivity + '\n'
        + ''.join(line + '\n' for line in extra_lines)
    )


def lint013_findings(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-013"]


def test_secret_var_with_default_fails_r_lint_013(tmp_path):
    write_corpus(tmp_path, {VAR_REL: var_text("secret", ["- default: abc123"])})

    report = spec_linter.lint(None, tmp_path)

    found = lint013_findings(report)
    assert found, "expected an R-LINT-013 finding, got: " + repr(field(report, "findings"))
    fails = [f for f in found if field(f, "severity") == "fail"]
    assert fails, "R-LINT-013 finding is not fail-severity: " + repr(found)
    assert any(str(field(f, "file")).replace("\\", "/").endswith(VAR_REL) for f in fails)
    assert field(report, "hard_failures") >= 1


def test_secret_var_with_default_fails_via_cli_json(tmp_path, capsys):
    write_corpus(tmp_path, {VAR_REL: var_text("secret", ["- default: abc123"])})

    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])

    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    assert any(f["rule_id"] == "R-LINT-013" and f["severity"] == "fail"
               for f in doc["findings"])
    assert doc["summary"]["hard_failures"] >= 1


def test_secret_var_without_default_or_example_has_no_r_lint_013(tmp_path):
    write_corpus(tmp_path, {VAR_REL: var_text("secret", [])})

    report = spec_linter.lint(None, tmp_path)

    assert lint013_findings(report) == []


def test_non_secret_var_with_default_has_no_r_lint_013(tmp_path):
    write_corpus(tmp_path, {VAR_REL: var_text("non-secret", ["- default: abc123"])})

    report = spec_linter.lint(None, tmp_path)

    assert lint013_findings(report) == []