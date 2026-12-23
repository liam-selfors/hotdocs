# hotdocs-criterion: sha256:e86fde1ecef1798be5af463b6f951af33c613b0807943447d4f49fe81bc2cba4
"""AC-LINT-011b: a Definitions entry for a glossary term that adds genuinely
new, component-specific nuance with low textual overlap against the
glossary's definition is a permitted delta, not a redefinition, so the
report contains no R-LINT-011 finding.
"""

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


GLOSSARY_DEFINITION = (
    "a reusable unit of output that every component produces when its "
    "build step runs, stored on disk under the shared widgets directory "
    "and read back by each downstream caller that asks for it."
)

GLOSSARY = (
    '# Glossary\n'
    '\n'
    'Canonical vocabulary for this spec corpus.\n'
    '\n'
    '- **Widget** — ' + GLOSSARY_DEFINITION + '\n'
)

# Genuinely new, component-specific nuance; shares almost no tokens with
# the glossary's definition.
DELTA_DEFINITION = (
    "in foo, additionally constrained: exactly the literal string `foo`, "
    "never persisted, held only in memory until make_foo() returns."
)


def component_with_definitions(entry_text):
    original = CLEAN_CORPUS['specs/components/foo/component.md']
    old = '## Definitions\n\nNo deltas from `specs/glossary.md`.\n'
    assert old in original
    new = '## Definitions\n\n- **Widget** — ' + entry_text + '\n'
    return original.replace(old, new)


def r_lint_011_findings(report):
    return [f for f in field(report, "findings")
            if field(f, "rule_id") == "R-LINT-011"]


def build(repo_root, entry_text):
    write_corpus(repo_root, {
        'specs/glossary.md': GLOSSARY,
        'specs/components/foo/component.md':
            component_with_definitions(entry_text),
    })


def test_low_overlap_delta_has_no_r_lint_011_finding(tmp_path):
    build(tmp_path, DELTA_DEFINITION)

    report = spec_linter.lint(None, tmp_path)

    found = r_lint_011_findings(report)
    assert found == [], found


def test_low_overlap_delta_has_no_r_lint_011_finding_in_cli_json(tmp_path, capsys):
    build(tmp_path, DELTA_DEFINITION)

    code = spec_linter.main(["--format=json", "--repo-root=" + str(tmp_path)])
    out = capsys.readouterr().out

    assert code in (0, 1)
    doc = json.loads(out)
    rule_ids = [f["rule_id"] for f in doc["findings"]]
    assert "R-LINT-011" not in rule_ids, doc["findings"]


def test_control_near_verbatim_copy_is_flagged(tmp_path):
    # Control: the same fixture shape with a verbatim copy of the glossary
    # text is a redefinition, proving the entry is recognized at all and
    # the clean result above is not vacuous.
    build(tmp_path, GLOSSARY_DEFINITION)

    report = spec_linter.lint(None, tmp_path)

    found = r_lint_011_findings(report)
    assert len(found) >= 1
    assert all(field(f, "severity") == "fail" for f in found)