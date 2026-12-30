# hotdocs-criterion: sha256:2522b7746847b9000d29d6d4457045f22a43e4bb17aed50f68288eea8a6e42ec
import importlib.util
import sys
from pathlib import Path

import pytest

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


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

REQ_001 = "# R-FOO-001\n\n**R-FOO-001** \u2014 `foo(x)` MUST return `2 * x`.\n"

LIBRARY_MD = "# Library\n\n```\nfoo(x: int) -> int\n```\n"

CONSTRAINTS_MD = "# Constraints\n\nNone.\n"


def criterion_text(criterion_id):
    return (
        "# " + criterion_id + "\n"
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


def build_corpus(repo_root):
    specs = repo_root / "specs"
    write(specs / "glossary.md", GLOSSARY)
    comp = specs / "components" / "foo"
    write(comp / "component.md", COMPONENT_MD)
    write(comp / "requirements" / "R-FOO-001.md", REQ_001)
    write(comp / "acceptance" / "AC-FOO-001.md", criterion_text("AC-FOO-001"))
    write(comp / "acceptance" / "AC-FOO-002.md", criterion_text("AC-FOO-002"))
    write(comp / "interface" / "library.md", LIBRARY_MD)
    write(comp / "constraints.md", CONSTRAINTS_MD)


def find_linter_path():
    starts = []
    try:
        starts.append(Path(spec_reviewer.__file__).resolve())
    except Exception:
        pass
    starts.append(Path.cwd().resolve())
    candidates = []
    for start in starts:
        for p in [start] + list(start.parents):
            if p.name == "gen":
                candidates.append(p / "spec-linter")
            candidates.append(p / "gen" / "spec-linter")
    for base in candidates:
        flat = base / "spec_linter.py"
        if flat.is_file():
            return flat
        pkg = base / "spec_linter" / "__init__.py"
        if pkg.is_file():
            return pkg
    return None


def assert_lint_clean(repo_root):
    path = find_linter_path()
    if path is None:
        return
    spec_linter = load_module(path, "spec_linter")
    assert spec_linter.lint(None, repo_root).hard_failures == 0


@pytest.fixture
def repo_root(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    build_corpus(root)
    assert_lint_clean(root)
    return root


def test_component_and_criterion_targets_resolve_to_sorted_union(repo_root):
    report = spec_reviewer.check(["comp-foo", "AC-FOO-001"], repo_root)
    assert list(field(report, "criteria_checked")) == ["AC-FOO-001", "AC-FOO-002"]


def test_unknown_criterion_id_raises_value_error(repo_root):
    with pytest.raises(ValueError):
        spec_reviewer.check(["AC-FOO-009"], repo_root)


def test_unknown_component_id_raises_value_error(repo_root):
    with pytest.raises(ValueError):
        spec_reviewer.check(["comp-nothing"], repo_root)