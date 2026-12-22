# hotdocs-criterion: sha256:1f5ad0fc2ce0f12af2ad422bc6c4c98f5601afbd60dc027f231ddf89a91e4a08
"""AC-LINT-011b: a Definitions entry for a glossary term that adds genuinely
new, component-specific nuance (low textual overlap with the glossary's own
definition) is a permitted delta, so lint reports no R-LINT-011 finding."""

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


GLOSSARY_DEFINITION = (
    "reusable rendering unit which the display system draws onto "
    "screen surfaces for visual presentation to viewers."
)

GLOSSARY_TEXT = (
    '# Glossary\n'
    '\n'
    'Canonical vocabulary for this spec corpus.\n'
    '\n'
    '- **Widget** — ' + GLOSSARY_DEFINITION + '\n'
)

DELTA_DEFINITION = (
    "inside foo, additionally carries cached checksums so repeated "
    "make_foo invocations skip recomputation entirely."
)

CLEAN_DEFINITIONS = 'No deltas from `specs/glossary.md`.\n'


def component_with_definition(local_text):
    original = CLEAN_CORPUS['specs/components/foo/component.md']
    assert CLEAN_DEFINITIONS in original
    return original.replace(
        CLEAN_DEFINITIONS,
        '- **Widget** — ' + local_text + '\n',
    )


def lint_findings(repo_root):
    report = spec_linter.lint(None, repo_root)
    return report, list(field(report, "findings"))


def rule_ids(findings):
    return [field(f, "rule_id") for f in findings]


def test_low_overlap_delta_is_not_a_redefinition(tmp_path):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY_TEXT,
        'specs/components/foo/component.md':
            component_with_definition(DELTA_DEFINITION),
    })

    report, findings = lint_findings(tmp_path)

    lint_011 = [f for f in findings if field(f, "rule_id") == "R-LINT-011"]
    assert lint_011 == [], (
        "a permitted delta must not be reported as R-LINT-011: "
        + repr([(field(f, "file"), field(f, "message")) for f in lint_011])
    )

    # And it is not reported in the JSON form of the report either.
    as_json = report.to_json()
    assert isinstance(as_json, dict)
    assert all(f["rule_id"] != "R-LINT-011" for f in as_json["findings"])


def test_low_overlap_delta_not_reported_by_cli_json(tmp_path, capsys):
    import json

    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY_TEXT,
        'specs/components/foo/component.md':
            component_with_definition(DELTA_DEFINITION),
    })

    spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out
    data = json.loads(out)
    assert all(f["rule_id"] != "R-LINT-011" for f in data["findings"])


def test_control_near_verbatim_copy_is_reported(tmp_path):
    # Control: the same fixture with the glossary's text copied verbatim is
    # a redefinition, so the delta case above is meaningful.
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY_TEXT,
        'specs/components/foo/component.md':
            component_with_definition(GLOSSARY_DEFINITION),
    })

    _report, findings = lint_findings(tmp_path)

    lint_011 = [f for f in findings if field(f, "rule_id") == "R-LINT-011"]
    assert len(lint_011) >= 1
    assert all(field(f, "severity") == "fail" for f in lint_011)
    assert all(
        field(f, "file") == "specs/components/foo/component.md"
        for f in lint_011
    )