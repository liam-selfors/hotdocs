# hotdocs-criterion: sha256:c435fbb8bf1d60814d2a57d5a1edd17d946ce3303c12eefec5524916175d7969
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
    changes = {
        CLI_PATH: (
            '# CLI\n'
            '\n'
            '```\n'
            'foo [--bar]\n'
            '```\n'
        ),
        AC_PATH: ac_without_kind,
    }
    write_corpus(repo_root, changes)


def test_text_output_lists_findings_then_summary_and_exits_1(tmp_path, capsys):
    build_corpus(tmp_path)

    report = spec_linter.lint(None, tmp_path)
    findings = list(field(report, "findings"))
    h = field(report, "hard_failures")
    w = field(report, "warnings")
    s = field(report, "skipped")
    # The fixture yields one warn and one fail finding.
    assert h == 1
    assert w == 1
    severities = sorted(str(field(f, "severity")) for f in findings)
    assert severities == ["fail", "warn"]

    capsys.readouterr()
    code = spec_linter.main(["--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out

    assert code == 1

    expected = []
    for f in findings:
        expected.append(
            f"{field(f, 'file')}:{field(f, 'line')}: "
            f"{field(f, 'severity')} {field(f, 'rule_id')}: {field(f, 'message')}"
        )
        rationale = field(f, "rationale")
        if rationale:
            expected.append("    rationale: " + str(rationale))
    expected.append(f"{h} hard failure(s), {w} warning(s), {s} skipped")

    assert out.splitlines() == expected
    assert out.splitlines()[-1] == "1 hard failure(s), 1 warning(s), " + str(s) + " skipped"


def test_json_output_is_report_to_json_with_indent_2(tmp_path, capsys):
    build_corpus(tmp_path)

    report = spec_linter.lint(None, tmp_path)
    expected = json.dumps(report.to_json(), indent=2) + "\n"

    capsys.readouterr()
    code = spec_linter.main(["--repo-root=" + str(tmp_path), "--format=json"])
    out = capsys.readouterr().out

    assert out == expected
    assert code == 1