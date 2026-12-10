# hotdocs-criterion: sha256:d019effa3d2c6dc69fff4661a1500b6c22d5a1890b3d4791481fdaf21a98ea5e
import importlib.util
import json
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


GLOSSARY = "# Glossary\n\n- **Foo** \u2014 a test term.\n"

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

REQUIREMENT = "# R-FOO-001\n\n**R-FOO-001** \u2014 `foo(x)` MUST return `2 * x`.\n"

CRITERION = (
    "# AC-FOO-001\n"
    "\n"
    "Covers: R-FOO-001\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given x = 2\n"
    "When foo(x) is called\n"
    "Then it returns 4\n"
    "```\n"
)

LIBRARY = "# Library\n\n```\nfoo(x: int) -> int\n```\n"

CONSTRAINTS = "# Constraints\n\nNone.\n"

REPLY = json.dumps(
    {
        "writable": False,
        "gaps": [
            {
                "kind": "guess",
                "missing": "the unit",
                "proposed_text": "x is in metres",
                "target_file": "specs/components/foo/interface/library.md",
            }
        ],
    }
)

EXPECTED_TEXT = (
    "# Proposals for AC-FOO-001\n"
    "\n"
    "- kind: guess\n"
    "  missing: the unit\n"
    "  target_file: specs/components/foo/interface/library.md\n"
    "  proposed_text: x is in metres\n"
)


def build_corpus(repo_root):
    specs = repo_root / "specs"
    comp = specs / "components" / "foo"
    (comp / "requirements").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "interface").mkdir(parents=True)
    (specs / "glossary.md").write_text(GLOSSARY, encoding="utf-8")
    (comp / "component.md").write_text(COMPONENT, encoding="utf-8")
    (comp / "requirements" / "R-FOO-001.md").write_text(REQUIREMENT, encoding="utf-8")
    (comp / "acceptance" / "AC-FOO-001.md").write_text(CRITERION, encoding="utf-8")
    (comp / "interface" / "library.md").write_text(LIBRARY, encoding="utf-8")
    (comp / "constraints.md").write_text(CONSTRAINTS, encoding="utf-8")


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec_linter = load_module(path, "spec_linter")
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def backend(prompt, model, **params):
    return {"text": REPLY, "model": model, "backend": "mock", "model_call_error": None}


def test_write_proposals_writes_one_file_per_criterion(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    assert_lint_clean(repo_root)

    report = spec_reviewer.check(
        ["AC-FOO-001"], repo_root, model="mock", llm_backend=backend, write_proposals=True
    )

    proposals = [Path(str(p)).as_posix() for p in field(report, "proposals")]
    assert proposals == [".hotdocs/proposals/AC-FOO-001.md"]

    written = repo_root / ".hotdocs" / "proposals" / "AC-FOO-001.md"
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == EXPECTED_TEXT


def test_without_write_proposals_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    assert_lint_clean(repo_root)

    report = spec_reviewer.check(
        ["AC-FOO-001"], repo_root, model="mock", llm_backend=backend
    )

    assert list(field(report, "proposals")) == []
    assert not (repo_root / ".hotdocs" / "proposals").exists()