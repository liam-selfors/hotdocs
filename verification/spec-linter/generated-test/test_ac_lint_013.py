# hotdocs-criterion: sha256:3b47fc8545ce83c0e183385c634b2820d43f4ce270c25985136a04a7691f4bef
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


VAR_PATH = 'specs/vars/api-token.md'


def var_text(extra_bullets):
    return (
        '---\n'
        'id: VAR-API-TOKEN\n'
        'title: API token\n'
        'status: draft\n'
        'owners: [team-a]\n'
        '---\n'
        '\n'
        '# API token\n'
        '\n'
        '- name: API_TOKEN\n'
        '- required: true\n'
        '- type: secret-ref\n'
        '- description: The token used to call the API.\n'
        '- sensitivity: secret\n'
        + extra_bullets
    )


SECRET_WITH_DEFAULT = var_text('- default: abc123\n')
SECRET_WITHOUT_DEFAULT = var_text('')


def lint013_fails(report):
    return [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-013" and field(f, "severity") == "fail"
    ]


def test_secret_var_with_default_has_fail_finding(tmp_path):
    write_corpus(tmp_path, {VAR_PATH: SECRET_WITH_DEFAULT})
    report = spec_linter.lint(None, tmp_path)
    found = lint013_fails(report)
    assert found, [
        (field(f, "rule_id"), field(f, "severity"), field(f, "message"))
        for f in field(report, "findings")
    ]
    assert any(field(f, "file") == VAR_PATH for f in found)
    assert field(report, "hard_failures") >= 1


def test_secret_var_without_default_has_no_lint013_finding(tmp_path):
    write_corpus(tmp_path, {VAR_PATH: SECRET_WITHOUT_DEFAULT})
    report = spec_linter.lint(None, tmp_path)
    assert not [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-013"
    ]


def test_cli_reports_fail_for_secret_var_with_default(tmp_path, capsys):
    write_corpus(tmp_path, {VAR_PATH: SECRET_WITH_DEFAULT})
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out)
    assert any(
        f["rule_id"] == "R-LINT-013" and f["severity"] == "fail"
        and f["file"] == VAR_PATH
        for f in data["findings"]
    )
    assert data["summary"]["hard_failures"] >= 1