# hotdocs-criterion: sha256:b6940a8f974372f12f99c1179023b8837fe57fbb643f545ee273c06a5520dd5a
import importlib.util
import json
import sys
from pathlib import Path

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GLOSSARY = "# Glossary\n\n- **Foo** — a test term.\n"

COMPONENT = (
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

REQUIREMENT = "# R-FOO-001\n\n**R-FOO-001** — `foo(x)` MUST return `2 * x`.\n"

LIBRARY = "# Library\n\n```\nfoo(x: int) -> int\n```\n"

CONSTRAINTS = "# Constraints\n\nNone.\n"


def criterion_text(criterion_id, then_line="Then it returns 4"):
    return (
        "# " + criterion_id + "\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x = 2\n"
        "When foo(x) is called\n"
        + then_line + "\n"
        "```\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root):
    specs = repo_root / "specs"
    write(specs / "glossary.md", GLOSSARY)
    comp = specs / "components" / "foo"
    write(comp / "component.md", COMPONENT)
    write(comp / "requirements" / "R-FOO-001.md", REQUIREMENT)
    write(comp / "acceptance" / "AC-FOO-001.md", criterion_text("AC-FOO-001"))
    write(comp / "acceptance" / "AC-FOO-002.md", criterion_text("AC-FOO-002"))
    write(comp / "interface" / "library.md", LIBRARY)
    write(comp / "constraints.md", CONSTRAINTS)


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


CONTRADICTION_REPLY = json.dumps({
    "writable": False,
    "gaps": [{
        "kind": "contradiction",
        "missing": "two vs three",
        "proposed_text": "p",
        "target_file": "t",
    }],
})

CLEAN_REPLY = json.dumps({"writable": True, "gaps": []})


def make_backend(log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        text = CONTRADICTION_REPLY if "AC-FOO-001" in prompt else CLEAN_REPLY
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}
    return backend


def call_count(log_path):
    if not log_path.exists():
        return 0
    return len([line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()])


def normalize(result):
    return [
        {"criterion_id": field(item, "criterion_id"), "missing": field(item, "missing")}
        for item in result
    ]


def run_check(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    assert_lint_clean(repo_root)
    log_path = tmp_path / "backend_calls.log"
    backend = make_backend(log_path)
    spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)
    return repo_root, log_path


def test_open_contradictions_returns_kept_contradiction_without_model_call(tmp_path):
    repo_root, log_path = run_check(tmp_path)
    calls_after_check = call_count(log_path)
    assert calls_after_check >= 2

    result = spec_reviewer.open_contradictions("comp-foo", repo_root)

    assert isinstance(result, list)
    assert normalize(result) == [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]
    assert call_count(log_path) == calls_after_check


def test_open_contradictions_ignores_verdict_for_changed_criterion(tmp_path):
    repo_root, log_path = run_check(tmp_path)
    calls_after_check = call_count(log_path)

    criterion_path = repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md"
    write(criterion_path, criterion_text("AC-FOO-001", "Then it returns 4 exactly"))

    result = spec_reviewer.open_contradictions("comp-foo", repo_root)

    assert list(result) == []
    assert call_count(log_path) == calls_after_check