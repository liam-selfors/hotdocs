# hotdocs-criterion: sha256:9a8bcfc003ac8a97ad1f1914072f550618b34639ed17eb9f14952de8778c103f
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
OLD_DEFS = 'No deltas from `specs/glossary.md`.\n'
NEW_DEFS = '- **Foo** — a widget the team sells by weight.\n'


def changes():
    original = CLEAN_CORPUS[COMPONENT]
    assert OLD_DEFS in original
    return {
        'specs/glossary.md': '# Glossary\n\n- **Foo** — a made thing.\n',
        COMPONENT: original.replace(OLD_DEFS, NEW_DEFS),
        'specs/components/foo/interface/cli.md': (
            '# CLI\n'
            '\n'
            '```\n'
            'foo make\n'
            '```\n'
        ),
    }


def build(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_corpus(repo_root, changes())
    return repo_root


def lint015(report):
    found = [f for f in field(report, "findings")
             if field(f, "rule_id") == "R-LINT-015"]
    return found


def lint015_json(report):
    data = report.to_json()
    assert isinstance(data, dict)
    return [f for f in data["findings"] if f["rule_id"] == "R-LINT-015"]


def counts(report):
    sevs = [field(f, "severity") for f in field(report, "findings")]
    return sevs.count("fail"), sevs.count("warn"), sevs.count("skipped")


def test_no_judge_skips_and_counts_match(tmp_path):
    repo_root = build(tmp_path)
    report = spec_linter.lint(None, repo_root)

    found = lint015(report)
    assert len(found) == 1
    assert field(found[0], "severity") == "skipped"

    fails, warns, skips = counts(report)
    assert warns >= 1
    assert skips >= 1
    assert field(report, "hard_failures") == fails
    assert field(report, "warnings") == warns
    assert field(report, "skipped") == skips

    summary = report.to_json()["summary"]
    assert summary == {"hard_failures": fails, "warnings": warns,
                       "skipped": skips}


def test_strict_counts_warns_as_failures(tmp_path):
    repo_root = build(tmp_path)
    plain = spec_linter.lint(None, repo_root)
    _, warns, _ = counts(plain)
    assert warns >= 1

    strict = spec_linter.lint(None, repo_root, strict=True)
    assert field(strict, "hard_failures") == warns


def test_judge_results(tmp_path):
    repo_root = build(tmp_path)
    calls = []

    def conflicting(term, local_text, glossary_text):
        calls.append((term, local_text, glossary_text))
        return (True, "contradicts the glossary")

    report = spec_linter.lint(None, repo_root, judge=conflicting)
    assert calls
    found = lint015(report)
    assert len(found) == 1
    assert field(found[0], "severity") == "fail"
    assert field(found[0], "rationale") == "contradicts the glossary"
    js = lint015_json(report)
    assert len(js) == 1
    assert js[0]["severity"] == "fail"
    assert js[0]["rationale"] == "contradicts the glossary"
    fails, warns, skips = counts(report)
    assert field(report, "hard_failures") == fails
    assert fails >= 1

    def consistent(term, local_text, glossary_text):
        return (False, "consistent")

    report = spec_linter.lint(None, repo_root, judge=consistent)
    assert lint015(report) == []
    assert lint015_json(report) == []

    def unable(term, local_text, glossary_text):
        return None

    report = spec_linter.lint(None, repo_root, judge=unable)
    found = lint015(report)
    assert len(found) == 1
    assert field(found[0], "severity") == "skipped"
    js = lint015_json(report)
    assert len(js) == 1
    assert js[0]["severity"] == "skipped"
    assert "rationale" not in js[0]