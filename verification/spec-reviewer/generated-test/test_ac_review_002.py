# hotdocs-criterion: sha256:f5213ec59fb5c2dc3bffee266386703e15794c861e63f33e3b898b490d1e40ab
import importlib.util
import sys
from pathlib import Path

import spec_reviewer


GLOSSARY = "# Glossary\n\n- **Foo** \u2014 a test term.\n"

COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [team-a]\n"
    "sealed: true\n"
    "source_path: legacy/foo/\n"
    "depends_on: []\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "## Purpose\n"
    "\n"
    "Foo doubles a number.\n"
)

REQUIREMENT_MD = "# R-FOO-001\n\n**R-FOO-001** \u2014 `foo(x)` MUST return `2 * x`.\n"

ACCEPTANCE_HEAD = "# AC-FOO-001\n\nCovers: R-FOO-001\n"
KIND_LINE = "Kind: generated-test\n"
ACCEPTANCE_BODY = (
    "\n"
    "```gherkin\n"
    "Given x = 2\n"
    "When foo(x) is called\n"
    "Then it returns 4\n"
    "```\n"
)

LIBRARY_MD = "# Library\n\n```\nfoo(x: int) -> int\n```\n"
CONSTRAINTS_MD = "# Constraints\n\nNone.\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root, with_kind=True):
    specs = repo_root / "specs"
    write(specs / "glossary.md", GLOSSARY)
    comp = specs / "components" / "foo"
    write(comp / "component.md", COMPONENT_MD)
    write(comp / "requirements" / "R-FOO-001.md", REQUIREMENT_MD)
    acceptance = ACCEPTANCE_HEAD + (KIND_LINE if with_kind else "") + ACCEPTANCE_BODY
    write(comp / "acceptance" / "AC-FOO-001.md", acceptance)
    write(comp / "interface" / "library.md", LIBRARY_MD)
    write(comp / "constraints.md", CONSTRAINTS_MD)
    return repo_root


def load_spec_linter():
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def make_counting_backend():
    calls = []

    def backend(prompt, model, **params):
        calls.append(prompt)
        return {
            "text": '{"writable": true, "gaps": []}',
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend, calls


def test_fail_lint_finding_stops_check_before_any_model_call(tmp_path):
    repo_root = build_corpus(tmp_path / "repo", with_kind=False)
    backend, calls = make_counting_backend()

    report = spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)

    lint_findings = field(report, "lint_findings")
    severities = [field(f, "severity") for f in lint_findings]
    assert "fail" in severities, lint_findings
    assert list(field(report, "criteria_checked")) == []
    assert len(calls) == 0


def test_main_reports_fail_lint_finding_and_exits_1(tmp_path, capsys):
    repo_root = build_corpus(tmp_path / "repo", with_kind=False)

    code = spec_reviewer.main(["comp-foo", "--repo-root", str(repo_root)])
    out = capsys.readouterr().out

    assert code == 1
    lines = out.splitlines()
    assert lines, "expected stdout output"
    first = lines[0]
    assert first.startswith("specs/components/foo/acceptance/"), first
    assert ": R-LINT-" in first, first


def test_lint_clean_corpus_proceeds_to_criteria(tmp_path):
    repo_root = build_corpus(tmp_path / "repo", with_kind=True)
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    report = spec_reviewer.check(["comp-foo"], repo_root)

    for f in field(report, "lint_findings"):
        assert field(f, "severity") != "fail", f
    assert len(list(field(report, "criteria_checked"))) > 0