# hotdocs-criterion: sha256:7e145fdaabf6a5ee4e18098af301ac5cab785d5cb59fd4ac85a0d3a7f6e15017
"""AC-LINT-031: R-LINT-031 warns for a component with an interface/cli.md
unless one of its requirements cites `interface/cli.md` and a criterion
covers that requirement."""

import importlib.util
import re
import sys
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


def _load_spec_linter():
    gen = next(p for p in Path(spec_linter.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = module
    spec.loader.exec_module(module)
    return module


CLI_DOC = (
    '# CLI\n'
    '\n'
    '```\n'
    'tool run [--format=json|text]\n'
    '```\n'
)


def component_md(slug, title):
    return (
        '---\n'
        'id: comp-' + slug + '\n'
        'title: ' + title + '\n'
        'status: draft\n'
        'owners: [team-a]\n'
        'depends_on: []\n'
        'realizes: [P-FOO]\n'
        'sealed: false\n'
        '---\n'
        '\n'
        '# ' + title + '\n'
        '\n'
        '## Purpose\n'
        '\n'
        'Makes a ' + slug + '.\n'
        '\n'
        '## Scope\n'
        '\n'
        '**In scope:** making a ' + slug + '. **Out of scope:** everything else.\n'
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
    )


def library_md(slug):
    return (
        '# Library\n'
        '\n'
        'One module file, `' + slug + '.py`.\n'
        '\n'
        '```\n'
        'make_' + slug + '() -> str\n'
        '```\n'
    )


def library_requirement(rid, slug):
    return (
        '# ' + rid + '\n'
        '\n'
        '**' + rid + '** — `make_' + slug + '()` MUST return the string `"'
        + slug + '"`.\n'
    )


def cli_requirement(rid):
    return (
        '# ' + rid + '\n'
        '\n'
        '**' + rid + '** — The CLI in `interface/cli.md` MUST accept '
        '`--format=json` and `--format json`, MUST treat `--format` given '
        'last with no value as a usage error, and MUST exit `0` on success '
        'and `2` on a usage error or unknown argument.\n'
    )


def criterion(aid, rid, when, then):
    return (
        '# ' + aid + '\n'
        '\n'
        'Covers: ' + rid + '\n'
        'Kind: generated-test\n'
        '\n'
        '```gherkin\n'
        'Given nothing\n'
        'When ' + when + '\n'
        'Then ' + then + '\n'
        '```\n'
    )


def constraints(title):
    return (
        '# ' + title + ' — Non-Functional Constraints\n'
        '\n'
        '- **Pure.** No I/O.\n'
    )


def build_fixture(repo_root):
    changes = {
        # First: cli.md, a requirement citing it, and a criterion covering it.
        'specs/components/foo/interface/cli.md': CLI_DOC,
        'specs/components/foo/requirements/R-FOO-002.md': cli_requirement('R-FOO-002'),
        'specs/components/foo/acceptance/AC-FOO-002.md': criterion(
            'AC-FOO-002', 'R-FOO-002', 'tool run --format=json is invoked',
            'the exit code is 0'),

        # Second: cli.md and a citing requirement with no covering criterion.
        'specs/components/bar/component.md': component_md('bar', 'Bar'),
        'specs/components/bar/requirements/R-BAR-001.md': library_requirement('R-BAR-001', 'bar'),
        'specs/components/bar/requirements/R-BAR-002.md': cli_requirement('R-BAR-002'),
        'specs/components/bar/interface/library.md': library_md('bar'),
        'specs/components/bar/interface/cli.md': CLI_DOC,
        'specs/components/bar/acceptance/AC-BAR-001.md': criterion(
            'AC-BAR-001', 'R-BAR-001', 'make_bar() is called',
            'the result is "bar"'),
        'specs/components/bar/constraints.md': constraints('Bar'),

        # Third: cli.md and no requirement citing it.
        'specs/components/baz/component.md': component_md('baz', 'Baz'),
        'specs/components/baz/requirements/R-BAZ-001.md': library_requirement('R-BAZ-001', 'baz'),
        'specs/components/baz/interface/library.md': library_md('baz'),
        'specs/components/baz/interface/cli.md': CLI_DOC,
        'specs/components/baz/acceptance/AC-BAZ-001.md': criterion(
            'AC-BAZ-001', 'R-BAZ-001', 'make_baz() is called',
            'the result is "baz"'),
        'specs/components/baz/constraints.md': constraints('Baz'),
    }
    write_corpus(repo_root, changes)


def _owner(finding, slugs):
    """Which fixture component a finding is about, by its file or message."""
    file = str(field(finding, "file")).replace("\\", "/")
    message = str(field(finding, "message"))
    owners = set()
    for slug in slugs:
        if file.startswith("specs/components/" + slug + "/"):
            owners.add(slug)
        if re.search(r"comp-" + re.escape(slug) + r"(?![\w-])", message):
            owners.add(slug)
    return owners


def test_ac_lint_031_cli_doc_needs_cited_and_covered_requirement(tmp_path):
    repo_root = tmp_path
    build_fixture(repo_root)
    linter = _load_spec_linter()

    report = linter.lint(None, repo_root)
    findings = [f for f in field(report, "findings")
                if field(f, "rule_id") == "R-LINT-031"]

    slugs = ["foo", "bar", "baz"]
    by_component = {s: [] for s in slugs}
    for f in findings:
        owners = _owner(f, slugs)
        assert len(owners) == 1, (
            "R-LINT-031 finding not attributable to exactly one component: "
            + repr((field(f, "file"), field(f, "message"))))
        by_component[owners.pop()].append(f)

    assert by_component["foo"] == [], (
        "component whose cited requirement is covered got R-LINT-031: "
        + repr([field(f, "message") for f in by_component["foo"]]))
    assert len(by_component["bar"]) >= 1, "comp-bar got no R-LINT-031 finding"
    assert len(by_component["baz"]) >= 1, "comp-baz got no R-LINT-031 finding"

    for f in findings:
        assert field(f, "severity") == "warn", repr(
            (field(f, "file"), field(f, "severity"), field(f, "message")))

    for slug in ("bar", "baz"):
        assert any(("comp-" + slug) in str(field(f, "message"))
                   for f in by_component[slug]), (
            "R-LINT-031 finding does not name comp-" + slug + ": "
            + repr([field(f, "message") for f in by_component[slug]]))