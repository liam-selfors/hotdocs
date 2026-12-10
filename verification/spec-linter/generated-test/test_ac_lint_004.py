# hotdocs-criterion: sha256:513d217318e09885d9f19924fb7aef23e5dc53d7f34fe27d525b576d1517d91c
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
    out = text.replace("foo", "bar").replace("FOO", "BAR").replace("Foo", "Bar")
    # bar still realizes the one existing capability, P-FOO
    return out.replace("P-BAR", "P-FOO")


def _bar_component_files():
    files = {}
    for rel, text in CLEAN_CORPUS.items():
        if rel.startswith("specs/components/foo/"):
            files[_to_bar(rel)] = _to_bar(text)
    return files


def _corpus_changes(foo_deps, bar_deps):
    changes = _bar_component_files()
    foo_root = CLEAN_CORPUS["specs/components/foo/component.md"]
    changes["specs/components/foo/component.md"] = foo_root.replace(
        "depends_on: []\n", "depends_on: " + foo_deps + "\n"
    )
    bar_root = changes["specs/components/bar/component.md"]
    changes["specs/components/bar/component.md"] = bar_root.replace(
        "depends_on: []\n", "depends_on: " + bar_deps + "\n"
    )
    return changes


def _cycle_findings(report):
    return [
        f for f in field(report, "findings")
        if field(f, "rule_id") == "R-LINT-004"
    ]


def test_acyclic_two_components_have_no_cycle_finding(tmp_path):
    write_corpus(tmp_path, _corpus_changes("[comp-bar]", "[]"))
    report = spec_linter.lint(None, tmp_path)
    assert _cycle_findings(report) == []
    assert field(report, "hard_failures") == 0


def test_mutual_depends_on_cycle_is_a_fail_naming_both(tmp_path):
    write_corpus(tmp_path, _corpus_changes("[comp-bar]", "[comp-foo]"))
    report = spec_linter.lint(None, tmp_path)
    cycle = _cycle_findings(report)
    assert cycle, "expected an R-LINT-004 finding, got: " + repr(field(report, "findings"))
    naming_both = [
        f for f in cycle
        if field(f, "severity") == "fail"
        and "comp-foo" in field(f, "message")
        and "comp-bar" in field(f, "message")
    ]
    assert naming_both, "no fail R-LINT-004 finding names both: " + repr(cycle)
    assert field(report, "hard_failures") >= 1


def test_cli_json_reports_cycle_and_exits_1(tmp_path, capsys):
    write_corpus(tmp_path, _corpus_changes("[comp-bar]", "[comp-foo]"))
    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    matches = [
        f for f in doc["findings"]
        if f["rule_id"] == "R-LINT-004"
        and f["severity"] == "fail"
        and "comp-foo" in f["message"]
        and "comp-bar" in f["message"]
    ]
    assert matches
    assert doc["summary"]["hard_failures"] >= 1