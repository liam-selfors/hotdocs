# hotdocs-criterion: sha256:04be42d2e8eed9e029c2f22212b3968e78fab1058554f848b3eb09cb7d229685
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT = 'specs/components/foo/component.md'
CLEAN_COMPONENT = CLEAN_CORPUS[COMPONENT]


def _component(realizes_line, sealed_line):
    text = CLEAN_COMPONENT
    text = text.replace('realizes: [P-FOO]\n', realizes_line)
    text = text.replace('sealed: false\n', sealed_line)
    return text


VARIANTS = {
    "empty-realizes-sealed-false": _component('realizes: []\n', 'sealed: false\n'),
    "no-realizes-sealed-false": _component('', 'sealed: false\n'),
    "empty-realizes-sealed-absent": _component('realizes: []\n', ''),
    "no-realizes-sealed-absent": _component('', ''),
}


def _r006_fails(report):
    return [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-006" and field(f, "severity") == "fail"
    ]


def test_clean_corpus_has_no_r_lint_006(tmp_path):
    write_corpus(tmp_path)
    report = spec_linter.lint(None, tmp_path)
    assert not [
        f for f in field(report, "findings") if field(f, "rule_id") == "R-LINT-006"
    ]


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_unsealed_component_without_realizes_fails_r_lint_006(tmp_path, variant):
    write_corpus(tmp_path, {COMPONENT: VARIANTS[variant]})
    report = spec_linter.lint(None, tmp_path)
    fails = _r006_fails(report)
    assert len(fails) >= 1
    assert any(field(f, "file") == COMPONENT for f in fails)
    assert field(report, "hard_failures") >= 1


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_report_json_contains_r_lint_006_fail(tmp_path, variant):
    write_corpus(tmp_path, {COMPONENT: VARIANTS[variant]})
    report = spec_linter.lint(None, tmp_path)
    data = report.to_json()
    if isinstance(data, str):
        data = json.loads(data)
    assert any(
        f["rule_id"] == "R-LINT-006" and f["severity"] == "fail"
        for f in data["findings"]
    )
    assert data["summary"]["hard_failures"] >= 1


def test_cli_reports_r_lint_006_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, {COMPONENT: VARIANTS["empty-realizes-sealed-false"]})
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out)
    assert any(
        f["rule_id"] == "R-LINT-006" and f["severity"] == "fail"
        for f in data["findings"]
    )


def test_sealed_component_without_realizes_is_not_r_lint_006(tmp_path):
    text = _component('realizes: []\n', 'sealed: true\nsource_path: legacy/foo/\n')
    write_corpus(tmp_path, {COMPONENT: text})
    report = spec_linter.lint(None, tmp_path)
    assert not _r006_fails(report)