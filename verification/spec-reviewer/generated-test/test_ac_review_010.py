# hotdocs-criterion: sha256:11bc226288c16e7bad7b4bc77611b12072b9604790192b626b6f50f8257fade8
import importlib.util
import sys
from pathlib import Path

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "```"

GLOSSARY = (
    "# Glossary\n"
    "\n"
    "- **Foo** \u2014 a test term, kept in `glossed_word`.\n"
)

FOO_COMPONENT = (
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

FOO_REQ = (
    "# R-FOO-001\n"
    "\n"
    "**R-FOO-001** \u2014 `foo(x)` MUST return `2 * x`.\n"
)

FOO_AC = (
    "# AC-FOO-001\n"
    "\n"
    "Covers: R-FOO-001\n"
    "Kind: generated-test\n"
    "\n"
    + FENCE + "gherkin\n"
    "Given x = 2\n"
    "When foo(x) is called\n"
    "Then it returns 4\n"
    + FENCE + "\n"
)

FOO_LIBRARY = (
    "# Library\n"
    "\n"
    + FENCE + "\n"
    "foo(x: int) -> int\n"
    + FENCE + "\n"
    "\n"
    "Returns `dep_word`.\n"
)

CONSTRAINTS = (
    "# Constraints\n"
    "\n"
    "None.\n"
)

BAZ_COMPONENT = (
    "---\n"
    "id: comp-baz\n"
    "title: Baz\n"
    "status: draft\n"
    "owners: [team-a]\n"
    "sealed: true\n"
    "source_path: legacy/baz/\n"
    "depends_on: [comp-foo]\n"
    "---\n"
    "\n"
    "# Baz\n"
    "\n"
    "## Purpose\n"
    "\n"
    "Baz adds one.\n"
)

BAZ_LIBRARY_LAST = "Returns `iface_word`."
BAZ_LIBRARY = (
    "# Library\n"
    "\n"
    + FENCE + "\n"
    "baz(x: int) -> int\n"
    + FENCE + "\n"
    "\n"
    + BAZ_LIBRARY_LAST + "\n"
)

BAZ_BOLD = "**R-BAZ-001** \u2014 `baz(x)` MUST return `x + 1`, as `seen`."
BAZ_REQ = (
    "# R-BAZ-001\n"
    "\n"
    + BAZ_BOLD + "\n"
)

BAZ_THEN = (
    "Then it returns 3, `dep_word`, `glossed_word`, `iface_word`, "
    "`nowhere_word` and `seen<x>`"
)
BAZ_AC = (
    "# AC-BAZ-001\n"
    "\n"
    "Covers: R-BAZ-001\n"
    "Kind: generated-test\n"
    "\n"
    + FENCE + "gherkin\n"
    "Given x = 2 and `given_word`\n"
    "When baz(x) is called\n"
    + BAZ_THEN + "\n"
    + FENCE + "\n"
)

FOO_LIBRARY_LAST = "Returns `dep_word`."


def build_corpus(repo_root):
    specs = repo_root / "specs"
    write(specs / "glossary.md", GLOSSARY)
    foo = specs / "components" / "foo"
    write(foo / "component.md", FOO_COMPONENT)
    write(foo / "requirements" / "R-FOO-001.md", FOO_REQ)
    write(foo / "acceptance" / "AC-FOO-001.md", FOO_AC)
    write(foo / "interface" / "library.md", FOO_LIBRARY)
    write(foo / "constraints.md", CONSTRAINTS)
    baz = specs / "components" / "baz"
    write(baz / "component.md", BAZ_COMPONENT)
    write(baz / "requirements" / "R-BAZ-001.md", BAZ_REQ)
    write(baz / "acceptance" / "AC-BAZ-001.md", BAZ_AC)
    write(baz / "interface" / "library.md", BAZ_LIBRARY)
    write(baz / "constraints.md", CONSTRAINTS)


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_ac_review_010_prompt_holds_bundle_fields(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    assert_lint_clean(repo_root)

    prompts = []

    def backend(prompt, model, **params):
        prompts.append(prompt)
        return {
            "text": '{"writable": true, "gaps": []}',
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    report = spec_reviewer.check(
        ["comp-baz"], repo_root, model="mock", llm_backend=backend
    )

    assert "AC-BAZ-001" in field(report, "criteria_checked")
    criterion_prompts = [p for p in prompts if "AC-BAZ-001" in p]
    assert len(criterion_prompts) == 1, prompts
    prompt = criterion_prompts[0]

    expected = [
        "comp-baz",
        "AC-BAZ-001",
        "R-BAZ-001",
        BAZ_THEN,
        BAZ_BOLD,
        BAZ_LIBRARY_LAST,
        "a test term",
        FOO_LIBRARY_LAST,
    ]
    for piece in expected:
        assert piece in prompt, "missing from prompt: " + repr(piece)