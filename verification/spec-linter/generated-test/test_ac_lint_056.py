# hotdocs-criterion: sha256:d96608cd104942a2938c70af484d1771562095a4120e6f7aef4ff01672608be3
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


AC_PATH = 'specs/components/foo/acceptance/AC-FOO-001.md'
CLI_PATH = 'specs/components/foo/interface/cli.md'


def build_corpus(repo_root):
    ac_without_kind = CLEAN_CORPUS[AC_PATH].replace('Kind: generated-test\n', '')
    assert ac_without_kind != CLEAN_CORPUS[AC_PATH]
    cli_text = (
        '# CLI\n'
        '\n'
        '```\n'
        'foo [--bar]\n'
        '```\n'
    )
    write_corpus(repo_root, {AC_PATH: ac_without_kind, CLI_PATH: cli_text})


def test_text_output_lists_each_finding_then_summary(tmp_path, capsys):
    repo_root = tmp_path
    build_corpus(repo_root)

    report = spec_linter.lint(None, repo_root)
    findings = list(field(report, "findings"))
    h = field(report, "hard_failures")
    w = field(report, "warnings")
    s = field(report, "skipped")
    assert h == 1
    assert w == 1
    assert len(findings) >= 2
    capsys.readouterr()

    code = spec_linter.main(["--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out

    assert code == 1

    expected = []
    for f in findings:
        expected.append(
            str(field(f, "file")) + ":" + str(field(f, "line")) + ": "
            + str(field(f, "severity")) + " " + str(field(f, "rule_id"))
            + ": " + str(field(f, "message"))
        )
        rationale = field(f, "rationale")
        if rationale:
            expected.append("    rationale: " + str(rationale))
    expected.append(
        str(h) + " hard failure(s), " + str(w) + " warning(s), "
        + str(s) + " skipped"
    )

    lines = out.splitlines()
    assert lines == expected
    assert lines[-1] == "1 hard failure(s), 1 warning(s), " + str(s) + " skipped"


def test_json_output_is_exactly_report_to_json(tmp_path, capsys):
    repo_root = tmp_path
    build_corpus(repo_root)

    report = spec_linter.lint(None, repo_root)
    expected = json.dumps(report.to_json(), indent=2) + "\n"
    capsys.readouterr()

    code = spec_linter.main(["--repo-root=" + str(repo_root), "--format=json"])
    out = capsys.readouterr().out

    assert code == 1
    assert out == expected