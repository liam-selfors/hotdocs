# hotdocs-criterion: sha256:c17ac17745270d4cf95630f15e09b8867657a906811bbd67792be5e8859cdc46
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


COMPONENT = 'specs/components/foo/component.md'
CLEAN_DEFINITIONS = 'No deltas from `specs/glossary.md`.\n'
CONFLICTING_DEFINITIONS = '- **Foo** — a widget the team sells by weight.\n'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_json(value):
    data = value.to_json()
    if isinstance(data, (str, bytes)):
        data = json.loads(data)
    return data


def changes():
    original = CLEAN_CORPUS[COMPONENT]
    assert CLEAN_DEFINITIONS in original
    component = original.replace(CLEAN_DEFINITIONS, CONFLICTING_DEFINITIONS)
    assert component != original
    return {
        'specs/glossary.md': '# Glossary\n\n- **Foo** — a made thing.\n',
        COMPONENT: component,
        'specs/components/foo/interface/cli.md': (
            '# CLI\n'
            '\n'
            '```\n'
            'foo make\n'
            '```\n'
        ),
    }


@pytest.fixture
def repo_root(tmp_path):
    write_corpus(tmp_path, changes())
    return tmp_path


def findings_of(report):
    return list(field(report, "findings"))


def lint015(report):
    return [f for f in findings_of(report) if field(f, "rule_id") == "R-LINT-015"]


def count(report, severity):
    return sum(1 for f in findings_of(report) if field(f, "severity") == severity)


def test_no_judge_reports_skipped_and_counts_match(repo_root):
    report = spec_linter.lint(None, repo_root)

    entry = lint015(report)
    assert len(entry) == 1
    assert field(entry[0], "severity") == "skipped"

    fails = count(report, "fail")
    warns = count(report, "warn")
    skips = count(report, "skipped")
    assert warns >= 1
    assert skips >= 1

    assert field(report, "hard_failures") == fails
    assert field(report, "warnings") == warns
    assert field(report, "skipped") == skips

    summary = as_json(report)["summary"]
    assert summary["hard_failures"] == fails
    assert summary["warnings"] == warns
    assert summary["skipped"] == skips


def test_strict_counts_warn_findings_as_failures(repo_root):
    report = spec_linter.lint(None, repo_root, strict=True)

    warns = count(report, "warn")
    assert warns >= 1
    assert field(report, "hard_failures") == warns


def test_judge_conflict_is_fail_with_rationale(repo_root):
    calls = []

    def judge(*args):
        calls.append(args)
        return (True, "contradicts the glossary")

    report = spec_linter.lint(None, repo_root, judge=judge)

    assert calls, "judge was never called"
    for args in calls:
        assert len(args) == 3

    entry = lint015(report)
    assert len(entry) == 1
    assert field(entry[0], "severity") == "fail"
    data = as_json(entry[0])
    assert data["rationale"] == "contradicts the glossary"


def test_judge_consistent_gives_no_finding(repo_root):
    def judge(*args):
        return (False, "consistent")

    report = spec_linter.lint(None, repo_root, judge=judge)

    assert lint015(report) == []


def test_judge_unable_is_skipped_without_rationale(repo_root):
    def judge(*args):
        return None

    report = spec_linter.lint(None, repo_root, judge=judge)

    entry = lint015(report)
    assert len(entry) == 1
    assert field(entry[0], "severity") == "skipped"
    data = as_json(entry[0])
    assert "rationale" not in data