# hotdocs-criterion: sha256:6293eb9c99d4f3b00ace8f9c36eef27f6986116af2bb1650af19aa63c1e39854
"""AC-LINT-011: a Definitions entry that near-verbatim copies a glossary
term's definition (token-overlap ratio >= 0.8) is a fail finding for
R-LINT-011."""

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


GLOSSARY_DEF = (
    "a widget is the small reusable unit of output that every foo "
    "component produces when make_foo is called by a caller"
)

# One word changed ("when" -> "whenever"): token overlap well above 0.8.
NEAR_COPY_DEF = (
    "a widget is the small reusable unit of output that every foo "
    "component produces whenever make_foo is called by a caller"
)

# A genuine delta sharing almost no tokens with the glossary text.
DISTINCT_DEF = (
    "here, additionally limited to blue gadgets stored inside cache "
    "folders during nightly runs"
)

GLOSSARY = (
    "# Glossary\n"
    "\n"
    "Canonical vocabulary.\n"
    "\n"
    "- **Widget** — " + GLOSSARY_DEF + ".\n"
)


def component_with_definition(text):
    original = CLEAN_CORPUS["specs/components/foo/component.md"]
    old = "No deltas from `specs/glossary.md`.\n"
    assert old in original
    return original.replace(old, "- **Widget** — " + text + ".\n")


def build(repo_root, local_text):
    write_corpus(repo_root, {
        "specs/glossary.md": GLOSSARY,
        "specs/components/foo/component.md": component_with_definition(local_text),
    })


def lint011(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-011"]


def test_near_verbatim_definition_is_fail_finding(tmp_path):
    build(tmp_path, NEAR_COPY_DEF)
    report = spec_linter.lint(None, tmp_path)
    found = lint011(report)
    assert found, "expected an R-LINT-011 finding"
    assert any(field(f, "severity") == "fail" for f in found)
    assert field(report, "hard_failures") >= 1


def test_identical_definition_is_fail_finding(tmp_path):
    build(tmp_path, GLOSSARY_DEF)
    report = spec_linter.lint(None, tmp_path)
    found = lint011(report)
    assert any(field(f, "severity") == "fail" for f in found)


def test_cli_exits_1_and_reports_rule(tmp_path, capsys):
    import json

    build(tmp_path, NEAR_COPY_DEF)
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    assert any(f["rule_id"] == "R-LINT-011" and f["severity"] == "fail"
               for f in doc["findings"])


def test_distinct_definition_is_not_flagged(tmp_path):
    build(tmp_path, DISTINCT_DEF)
    report = spec_linter.lint(None, tmp_path)
    assert lint011(report) == []