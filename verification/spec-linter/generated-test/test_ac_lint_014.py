# hotdocs-criterion: sha256:fb5b05ca610fed113c3c57bc1e44c723e3c1d4de4d771e59bb5aec65ccafc4f7
"""AC-LINT-014: two corpus glossaries under specs/ with no architecture/-level
bounded-context split decision give a fail-severity R-LINT-014 finding."""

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


def sev(finding):
    s = field(finding, "severity")
    return getattr(s, "value", s)


MAIN_GLOSSARY = (
    '# Glossary\n'
    '\n'
    'Canonical vocabulary for this spec corpus.\n'
    '\n'
    '- **Foo** — a thing that is made.\n'
)

SECOND_GLOSSARY = (
    '# Billing Glossary\n'
    '\n'
    'Canonical vocabulary for this spec corpus, billing terms.\n'
    '\n'
    '- **Invoice** — a request for payment.\n'
)

TWO_GLOSSARIES = {
    'specs/glossary.md': MAIN_GLOSSARY,
    'specs/glossary-billing.md': SECOND_GLOSSARY,
}


def lint014(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-014"]


def test_single_glossary_gives_no_r_lint_014(tmp_path):
    write_corpus(tmp_path, {'specs/glossary.md': MAIN_GLOSSARY})
    report = spec_linter.lint(None, tmp_path)
    assert lint014(report) == []


def test_two_glossaries_without_split_decision_fail_r_lint_014(tmp_path):
    write_corpus(tmp_path, TWO_GLOSSARIES)
    report = spec_linter.lint(None, tmp_path)
    found = lint014(report)
    assert any(sev(f) == "fail" for f in found), found
    files = [field(f, "file") for f in found]
    assert "specs/glossary-billing.md" in files
    assert "specs/glossary.md" not in files
    assert len(found) == 1
    assert field(report, "hard_failures") >= 1


def test_bounded_context_decision_suppresses_r_lint_014(tmp_path):
    changes = dict(TWO_GLOSSARIES)
    changes['specs/architecture/billing-split.md'] = (
        '---\n'
        'id: arch-billing-split\n'
        'title: Billing Split\n'
        'status: draft\n'
        'owners: [team-a]\n'
        '---\n'
        '\n'
        '# Billing Split\n'
        '\n'
        'Billing is a separate Bounded Context with its own glossary.\n'
    )
    write_corpus(tmp_path, changes)
    report = spec_linter.lint(None, tmp_path)
    assert lint014(report) == []


def test_cli_reports_r_lint_014_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, TWO_GLOSSARIES)
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out)
    found = [f for f in data["findings"] if f["rule_id"] == "R-LINT-014"]
    assert any(f["severity"] == "fail"
               and f["file"] == "specs/glossary-billing.md" for f in found)