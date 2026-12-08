# hotdocs-criterion: sha256:6e534038a98b7e9e2620d1a2c184145577099ccaa90d4f78c2b082ad4f7e6726
"""AC-LINT-011b: a Definitions entry for a glossary term that adds genuinely
new, component-specific nuance (low textual overlap with the glossary's
definition) is a permitted delta, so the report has no R-LINT-011 finding."""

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


GLOSSARY = (
    '# Glossary\n'
    '\n'
    'Canonical vocabulary for this spec corpus.\n'
    '\n'
    '- **Blast radius** — the minimal set of components impact-analyzer\n'
    '  determines need regeneration/re-verification for a given spec change.\n'
)

# Same term, but with genuinely new, component-specific nuance that shares
# essentially no tokens with the glossary's own definition text.
LOCAL_ENTRY = (
    '- **Blast radius** — in Foo, additionally sorted topologically: leaf\n'
    '  dependencies print first within its textual output listing.\n'
)


def _component_with_delta():
    original = CLEAN_CORPUS['specs/components/foo/component.md']
    replaced = original.replace(
        'No deltas from `specs/glossary.md`.\n',
        LOCAL_ENTRY,
    )
    assert replaced != original
    return replaced


def _build(tmp_path):
    write_corpus(tmp_path, {
        'specs/glossary.md': GLOSSARY,
        'specs/components/foo/component.md': _component_with_delta(),
    })
    return tmp_path


def _rule_ids(findings):
    return [field(f, 'rule_id') for f in findings]


def test_permitted_delta_has_no_r_lint_011_finding_library(tmp_path):
    repo_root = _build(tmp_path)

    report = spec_linter.lint(None, repo_root)

    findings = list(field(report, 'findings'))
    assert 'R-LINT-011' not in _rule_ids(findings), [
        (field(f, 'rule_id'), field(f, 'file'), field(f, 'message'))
        for f in findings
    ]


def test_permitted_delta_has_no_r_lint_011_finding_strict(tmp_path):
    repo_root = _build(tmp_path)

    report = spec_linter.lint(None, repo_root, strict=True)

    assert 'R-LINT-011' not in _rule_ids(field(report, 'findings'))


def test_permitted_delta_has_no_r_lint_011_finding_cli(tmp_path, capsys):
    repo_root = _build(tmp_path)

    code = spec_linter.main(['--format=json', '--repo-root=' + str(repo_root)])

    out = capsys.readouterr().out
    assert code in (0, 1)
    doc = json.loads(out)
    rule_ids = [f['rule_id'] for f in doc['findings']]
    assert 'R-LINT-011' not in rule_ids, doc['findings']