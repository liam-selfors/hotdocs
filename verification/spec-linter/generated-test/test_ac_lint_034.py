# hotdocs-criterion: sha256:ab0c48f869b7cf8e05fd9977fa9056c4d4d972212110ca709c28448ce33dd358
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


def as_json(value):
    data = value.to_json()
    if isinstance(data, (bytes, bytearray)):
        data = data.decode("utf-8")
    if isinstance(data, str):
        data = json.loads(data)
    return data


COMPONENT_MD = 'specs/components/foo/component.md'
OLD_DEFINITIONS = 'No deltas from `specs/glossary.md`.\n'
NEW_DEFINITIONS = '- **Foo** — a widget the team sells by weight.\n'


def _changes():
    component = CLEAN_CORPUS[COMPONENT_MD]
    assert OLD_DEFINITIONS in component
    component = component.replace(OLD_DEFINITIONS, NEW_DEFINITIONS)
    return {
        'specs/glossary.md': (
            '# Glossary\n'
            '\n'
            '- **Foo** — a made thing.\n'
        ),
        COMPONENT_MD: component,
        'specs/components/foo/interface/cli.md': (
            '# CLI\n'
            '\n'
            '```\n'
            'foo [--bar]\n'
            '```\n'
        ),
    }


@pytest.fixture
def repo_root(tmp_path):
    write_corpus(tmp_path, _changes())
    return tmp_path


def _lint015(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-015"]


def _lint015_json(report):
    data = as_json(report)
    return [f for f in data["findings"] if f["rule_id"] == "R-LINT-015"]


def _count(report, severity):
    return sum(1 for f in field(report, "findings")
               if field(f, "severity") == severity)


def test_no_judge_reports_skipped_and_counts_match(repo_root):
    report = spec_linter.lint(None, repo_root)

    entries = _lint015(report)
    assert len(entries) == 1
    assert field(entries[0], "severity") == "skipped"

    n_fail = _count(report, "fail")
    n_warn = _count(report, "warn")
    n_skipped = _count(report, "skipped")
    assert n_skipped >= 1

    assert field(report, "hard_failures") == n_fail
    assert field(report, "warnings") == n_warn
    assert field(report, "skipped") == n_skipped

    summary = as_json(report)["summary"]
    assert summary["hard_failures"] == n_fail
    assert summary["warnings"] == n_warn
    assert summary["skipped"] == n_skipped


def test_strict_counts_warns_as_hard_failures(repo_root):
    report = spec_linter.lint(None, repo_root, strict=True)
    n_warn = _count(report, "warn")
    assert n_warn >= 1
    assert field(report, "hard_failures") == n_warn


def test_judge_conflict_gives_fail_with_rationale(repo_root):
    def judge(term, local_text, glossary_text):
        return (True, "contradicts the glossary")

    report = spec_linter.lint(None, repo_root, judge=judge)
    entries = _lint015(report)
    assert len(entries) == 1
    assert field(entries[0], "severity") == "fail"

    json_entries = _lint015_json(report)
    assert len(json_entries) == 1
    assert json_entries[0]["severity"] == "fail"
    assert json_entries[0]["rationale"] == "contradicts the glossary"


def test_judge_consistent_gives_no_finding(repo_root):
    def judge(term, local_text, glossary_text):
        return (False, "consistent")

    report = spec_linter.lint(None, repo_root, judge=judge)
    assert _lint015(report) == []
    assert _lint015_json(report) == []


def test_judge_none_gives_skipped_without_rationale(repo_root):
    def judge(term, local_text, glossary_text):
        return None

    report = spec_linter.lint(None, repo_root, judge=judge)
    entries = _lint015(report)
    assert len(entries) == 1
    assert field(entries[0], "severity") == "skipped"

    json_entries = _lint015_json(report)
    assert len(json_entries) == 1
    assert json_entries[0]["severity"] == "skipped"
    assert "rationale" not in json_entries[0]