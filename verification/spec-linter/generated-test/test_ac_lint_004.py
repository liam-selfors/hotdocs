# hotdocs-criterion: sha256:341854bfc062bed7b9fc06545f3c2cdd4433b8067a2581ce924a906f07b0184a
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


def _to_bar(text):
    return text.replace("foo", "bar").replace("FOO", "BAR").replace("Foo", "Bar")


def _changes(foo_deps, bar_deps):
    """Clean corpus plus a second component comp-bar, both realizing P-FOO,
    with the given depends_on lists."""
    changes = {}
    for rel, text in CLEAN_CORPUS.items():
        if not rel.startswith("specs/components/foo/"):
            continue
        bar_rel = _to_bar(rel)
        bar_text = _to_bar(text)
        if rel.endswith("component.md"):
            bar_text = bar_text.replace("realizes: [P-BAR]", "realizes: [P-FOO]")
            bar_text = bar_text.replace("depends_on: []", "depends_on: [" + bar_deps + "]")
            foo_text = text.replace("depends_on: []", "depends_on: [" + foo_deps + "]")
            changes[rel] = foo_text
        changes[bar_rel] = bar_text
    return changes


def _cycle_findings(report):
    return [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-004"
    ]


def test_cycle_between_two_components_is_fail_finding_naming_both(tmp_path):
    write_corpus(tmp_path, _changes("comp-bar", "comp-foo"))

    report = spec_linter.lint(None, tmp_path)

    cycle = _cycle_findings(report)
    assert cycle, "expected an R-LINT-004 finding, got: " + repr(field(report, "findings"))
    naming_both = [
        f for f in cycle
        if field(f, "severity") == "fail"
        and "comp-foo" in field(f, "message")
        and "comp-bar" in field(f, "message")
    ]
    assert naming_both, "no fail R-LINT-004 finding names both comp-foo and comp-bar: " + repr(cycle)
    assert field(report, "hard_failures") >= 1


def test_acyclic_dependency_has_no_cycle_finding(tmp_path):
    write_corpus(tmp_path, _changes("comp-bar", ""))

    report = spec_linter.lint(None, tmp_path)

    assert _cycle_findings(report) == []


def test_cli_reports_cycle_in_json_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, _changes("comp-bar", "comp-foo"))

    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])

    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    matching = [
        f for f in doc["findings"]
        if f["rule_id"] == "R-LINT-004"
        and f["severity"] == "fail"
        and "comp-foo" in f["message"]
        and "comp-bar" in f["message"]
    ]
    assert matching, "no fail R-LINT-004 finding naming both components: " + out
    assert doc["summary"]["hard_failures"] >= 1