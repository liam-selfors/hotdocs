# hotdocs-criterion: sha256:426ab5564f5bacb7b5f28bebc69f159d3916fcdd9bfc242396a9cd259d6d9789
"""AC-LINT-031: R-LINT-031 warns for a component whose interface/cli.md is
not cited by a covered requirement, and only for those components."""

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


def cli_doc(cmd):
    return (
        '# CLI\n'
        '\n'
        '```\n'
        + cmd + ' [--verbose]\n'
        '```\n'
    )


def clone_component(slug, upper, title):
    """Copy comp-foo's files as a new component comp-<slug>."""
    out = {}
    for rel, text in CLEAN_CORPUS.items():
        if not rel.startswith('specs/components/foo/'):
            continue
        new_rel = rel.replace('specs/components/foo/', 'specs/components/' + slug + '/')
        new_rel = new_rel.replace('R-FOO-', 'R-' + upper + '-').replace('AC-FOO-', 'AC-' + upper + '-')
        new_text = (
            text.replace('comp-foo', 'comp-' + slug)
            .replace('title: Foo', 'title: ' + title)
            .replace('# Foo', '# ' + title)
            .replace('R-FOO-', 'R-' + upper + '-')
            .replace('AC-FOO-', 'AC-' + upper + '-')
        )
        out[new_rel] = new_text
    return out


def citing_requirement(req_id):
    return (
        '# ' + req_id + '\n'
        '\n'
        '**' + req_id + '** — The command in `interface/cli.md` MUST exit '
        '`0` on success and `2` on a usage error.\n'
    )


def covering_criterion(ac_id, req_id):
    return (
        '# ' + ac_id + '\n'
        '\n'
        'Covers: ' + req_id + '\n'
        'Kind: generated-test\n'
        '\n'
        '```gherkin\n'
        'Given no arguments\n'
        'When the command runs\n'
        'Then it exits 0\n'
        '```\n'
    )


def build_changes():
    changes = {}
    # First: comp-foo has cli.md, a citing requirement, and a covering criterion.
    changes['specs/components/foo/interface/cli.md'] = cli_doc('foo')
    changes['specs/components/foo/requirements/R-FOO-002.md'] = citing_requirement('R-FOO-002')
    changes['specs/components/foo/acceptance/AC-FOO-002.md'] = covering_criterion('AC-FOO-002', 'R-FOO-002')

    # Second: comp-bar has cli.md and a citing requirement no criterion covers.
    changes.update(clone_component('bar', 'BAR', 'Bar'))
    changes['specs/components/bar/interface/cli.md'] = cli_doc('bar')
    changes['specs/components/bar/requirements/R-BAR-002.md'] = citing_requirement('R-BAR-002')

    # Third: comp-baz has cli.md and no requirement citing it.
    changes.update(clone_component('baz', 'BAZ', 'Baz'))
    changes['specs/components/baz/interface/cli.md'] = cli_doc('baz')
    return changes


def test_only_uncited_or_uncovered_cli_components_get_r_lint_031_warn(tmp_path):
    repo_root = tmp_path
    write_corpus(repo_root, build_changes())

    report = spec_linter.lint(None, repo_root)
    findings = list(field(report, "findings"))
    cli_findings = [f for f in findings if field(f, "rule_id") == "R-LINT-031"]

    messages = [field(f, "message") for f in cli_findings]
    assert len(cli_findings) == 2, messages

    for f in cli_findings:
        assert field(f, "severity") == "warn", (field(f, "message"), field(f, "severity"))

    def mentions(f, comp_id):
        return comp_id in field(f, "message") or comp_id[len("comp-"):] in str(field(f, "file")).split("/")

    bar = [f for f in cli_findings if "comp-bar" in field(f, "message")]
    baz = [f for f in cli_findings if "comp-baz" in field(f, "message")]
    foo = [f for f in cli_findings if "comp-foo" in field(f, "message")]

    assert len(bar) == 1, messages
    assert len(baz) == 1, messages
    assert foo == [], messages
    for f in cli_findings:
        assert "specs/components/foo/" not in str(field(f, "file")), (field(f, "file"), messages)