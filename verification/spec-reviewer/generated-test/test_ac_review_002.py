# hotdocs-criterion: sha256:1ac6cc186ec76d0b782d4b5532a67840eb2d307b4f5b89f5b703edbd7ddaf32b
import importlib.util
import sys
from pathlib import Path

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


GLOSSARY = "# Glossary\n\n- **Foo** — a test term.\n"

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

REQUIREMENT_MD = "# R-FOO-001\n\n**R-FOO-001** — `foo(x)` MUST return `2 * x`.\n"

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


def make_counting_backend(log_path):
    log_path.write_text("", encoding="utf-8")

    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        return {
            "text": '{"writable": true, "gaps": []}',
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


def call_count(log_path):
    if not log_path.exists():
        return 0
    return len([ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()])


def load_spec_linter():
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    return load_module(path, "spec_linter")


def test_fail_lint_stops_check_without_model_calls(tmp_path):
    repo_root = build_corpus(tmp_path / "repo", with_kind=False)
    log_path = tmp_path / "backend_calls.log"
    backend = make_counting_backend(log_path)

    report = spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)

    lint_findings = field(report, "lint_findings")
    severities = [field(f, "severity") for f in lint_findings]
    assert "fail" in severities, lint_findings
    assert list(field(report, "criteria_checked")) == []
    assert call_count(log_path) == 0


def test_main_reports_fail_lint_finding_and_exits_1(tmp_path, capsys):
    repo_root = build_corpus(tmp_path / "repo", with_kind=False)

    code = spec_reviewer.main(["comp-foo", "--repo-root", str(repo_root)])
    out = capsys.readouterr().out

    assert code == 1
    lines = out.splitlines()
    assert lines, "no stdout output"
    first = lines[0]
    assert first.startswith("specs/components/foo/acceptance/"), first
    assert ": R-LINT-" in first, first


def test_lint_clean_corpus_is_checked(tmp_path):
    repo_root = build_corpus(tmp_path / "repo", with_kind=True)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    report = spec_reviewer.check(["comp-foo"], repo_root)

    lint_findings = field(report, "lint_findings")
    for f in lint_findings:
        assert field(f, "severity") != "fail", f
    assert len(list(field(report, "criteria_checked"))) > 0