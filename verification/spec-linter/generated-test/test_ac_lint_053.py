# hotdocs-criterion: sha256:b6ac65d840c832fedbde56f260894f59ebc4bf38e35a8008e8ccbe1f6c5d0f60
"""AC-LINT-053: lint reports upstream-linker's check findings as R-LINT-041."""

from pathlib import Path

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


def write_stand_in(repo_root, log_path, findings):
    source = (
        "class UpstreamError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "FINDINGS = " + repr(findings) + "\n"
        "\n"
        "\n"
        "def check(repo_root):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(repr(repo_root) + '\\n')\n"
        "    return [dict(f) for f in FINDINGS]\n"
    )
    path = repo_root / "gen" / "upstream-linker" / "upstream_linker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def setup(tmp_path, findings):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_corpus(repo_root)
    log_path = tmp_path / "upstream-check.log"
    write_stand_in(repo_root, log_path, findings)
    return repo_root, log_path


def read_log_lines(log_path):
    assert log_path.is_file(), "stand-in check was never called"
    return log_path.read_text(encoding="utf-8").splitlines()


def test_findings_reported_in_order_as_r_lint_041(tmp_path):
    returned = [
        {"file": "hotdocs.toml",
         "message": "upstream up: upfoo is not installed in the python environment"},
        {"file": "gen/up--foo/up__foo.py",
         "message": "run hotdocs upstream sync"},
    ]
    repo_root, log_path = setup(tmp_path, returned)

    report = spec_linter.lint(None, repo_root)

    findings = list(field(report, "findings"))
    upstream = [f for f in findings if field(f, "rule_id") == "R-LINT-041"]
    assert len(upstream) == 2
    assert len(findings) == 2, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message")) for f in findings
    ]

    first, second = upstream
    assert field(first, "severity") == "fail"
    assert field(first, "line") == 1
    assert field(first, "file") == "hotdocs.toml"
    assert field(first, "message") == (
        "upstream up: upfoo is not installed in the python environment"
    )

    assert field(second, "severity") == "fail"
    assert field(second, "line") == 1
    assert field(second, "file") == "gen/up--foo/up__foo.py"
    assert field(second, "message") == "run hotdocs upstream sync"

    assert field(report, "hard_failures") == 2

    lines = read_log_lines(log_path)
    assert len(lines) == 1, lines
    assert lines[0].startswith("PosixPath(") or lines[0].startswith("WindowsPath("), lines[0]


def test_empty_check_gives_no_findings(tmp_path):
    repo_root, log_path = setup(tmp_path, [])

    report = spec_linter.lint(None, repo_root)

    findings = list(field(report, "findings"))
    assert findings == [], [
        (field(f, "rule_id"), field(f, "file"), field(f, "message")) for f in findings
    ]

    lines = read_log_lines(log_path)
    assert len(lines) == 1, lines