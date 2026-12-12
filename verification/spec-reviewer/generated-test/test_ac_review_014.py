# hotdocs-criterion: sha256:07ab6817cbf91015e8d1a9c3deee0829b2557080f329b791be21b633d1529c19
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


def criterion(criterion_id, then_line="Then it returns 4"):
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


LIBRARY = "# Library\n\n```\nfoo(x: int) -> int\n```\n"
CONSTRAINTS = "# Constraints\n\nNone.\n"

CONTRADICTION_REPLY = json.dumps(
    {
        "writable": False,
        "gaps": [
            {
                "kind": "contradiction",
                "missing": "two vs three",
                "proposed_text": "p",
                "target_file": "t",
            }
        ],
    }
)
CLEAN_REPLY = json.dumps({"writable": True, "gaps": []})


def build_corpus(repo_root):
    specs = repo_root / "specs"
    comp = specs / "components" / "foo"
    (comp / "requirements").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "interface").mkdir(parents=True)
    (specs / "glossary.md").write_text(GLOSSARY, encoding="utf-8")
    (comp / "component.md").write_text(COMPONENT, encoding="utf-8")
    (comp / "requirements" / "R-FOO-001.md").write_text(REQUIREMENT, encoding="utf-8")
    (comp / "acceptance" / "AC-FOO-001.md").write_text(criterion("AC-FOO-001"), encoding="utf-8")
    (comp / "acceptance" / "AC-FOO-002.md").write_text(criterion("AC-FOO-002"), encoding="utf-8")
    (comp / "interface" / "library.md").write_text(LIBRARY, encoding="utf-8")
    (comp / "constraints.md").write_text(CONSTRAINTS, encoding="utf-8")


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def make_backend(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        text = CONTRADICTION_REPLY if "AC-FOO-001" in prompt else CLEAN_REPLY
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def run_check(repo_root, prompts):
    build_corpus(repo_root)
    assert_lint_clean(repo_root)
    backend = make_backend(prompts)
    spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)


def test_open_contradictions_returns_kept_contradiction_without_model_call(tmp_path):
    repo_root = tmp_path
    prompts = []
    run_check(repo_root, prompts)
    assert any("AC-FOO-001" in p for p in prompts)
    calls_after_check = len(prompts)

    result = spec_reviewer.open_contradictions("comp-foo", repo_root)

    assert len(prompts) == calls_after_check
    result = list(result)
    assert len(result) == 1
    entry = result[0]
    assert field(entry, "criterion_id") == "AC-FOO-001"
    assert field(entry, "missing") == "two vs three"
    if isinstance(entry, dict):
        assert result == [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]


def test_open_contradictions_ignores_verdict_for_changed_criterion(tmp_path):
    repo_root = tmp_path
    prompts = []
    run_check(repo_root, prompts)

    ac_path = repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md"
    ac_path.write_text(criterion("AC-FOO-001", "Then it returns exactly 4"), encoding="utf-8")
    assert_lint_clean(repo_root)

    result = spec_reviewer.open_contradictions("comp-foo", repo_root)

    assert list(result) == []