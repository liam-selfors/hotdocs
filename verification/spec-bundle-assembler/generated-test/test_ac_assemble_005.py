# hotdocs-criterion: sha256:1dc025598b4592d9cbe03ff0997569269ca6e54335feb0572a5c9277a5bec4fe
# Test for AC-ASSEMBLE-005 (covers R-ASSEMBLE-005): a hard-fail spec-linter
# finding in the target component's own component.md makes both `assemble`
# and `assemble_criterion` refuse with PreconditionFailure, returning no bundle.
import importlib.util
import sys
from pathlib import Path

import pytest

import spec_bundle_assembler


def component_files(slug, depends_on="[]", extra_frontmatter="", purpose="Foo doubles a number."):
    """The files of one fixture component, keyed by path under repo_root."""
    upper = slug.upper()
    base = f"specs/components/{slug}/"
    return {
        base + "component.md": (
            "---\n"
            f"id: comp-{slug}\n"
            f"title: {slug.capitalize()}\n"
            "status: draft\n"
            "owners: [team-a]\n"
            "sealed: true\n"
            f"source_path: legacy/{slug}/\n"
            f"depends_on: {depends_on}\n"
            + extra_frontmatter +
            "---\n"
            "\n"
            f"# {slug.capitalize()}\n"
            "\n"
            "## Purpose\n"
            "\n"
            f"{purpose}\n"
        ),
        base + f"requirements/R-{upper}-001.md": (
            f"# R-{upper}-001\n"
            "\n"
            f"**R-{upper}-001** — `foo(x)` MUST return `2 * x`.\n"
        ),
        base + f"acceptance/AC-{upper}-001.md": (
            f"# AC-{upper}-001\n"
            "\n"
            f"Covers: R-{upper}-001\n"
            "Kind: generated-test\n"
            "\n"
            "```gherkin\n"
            "Given x = 2\n"
            "When foo(x) is called\n"
            "Then it returns 4\n"
            "```\n"
        ),
        base + "interface/library.md": "# Library\n\n```\nfoo(x: int) -> int\n```\n",
        base + "constraints.md": "# Constraints\n\nNone.\n",
    }


def write_fixture(repo_root, files):
    files = {"specs/glossary.md": "# Glossary\n\n- **Foo** — a test term.\n", **files}
    for rel, text in files.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_spec_linter():
    """Load spec_linter from the tool root, or return None when there is none."""
    gen = next(
        (p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen"),
        None,
    )
    if gen is None:
        return None
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


COMPONENT_MD = "specs/components/foo/component.md"


def _norm(file_value):
    return "" if file_value is None else str(file_value).replace("\\", "/")


@pytest.fixture
def dirty_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    # A depends_on entry naming a component that does not exist is a
    # fail-severity finding reported against foo's own component.md.
    write_fixture(repo_root, component_files("foo", depends_on="[comp-nonexistent]"))

    spec_linter = load_spec_linter()
    if spec_linter is not None:
        report = spec_linter.lint(None, repo_root)
        assert field(report, "hard_failures") >= 1
        findings = field(report, "findings")
        in_component_md = [
            f for f in findings
            if field(f, "severity") == "fail" and _norm(field(f, "file")).endswith(COMPONENT_MD)
        ]
        assert in_component_md, (
            "fixture precondition: expected a hard-fail finding in foo's component.md, got "
            + repr([(field(f, "file"), field(f, "rule_id"), field(f, "severity")) for f in findings])
        )
    return repo_root


def test_assemble_refuses_with_precondition_failure(dirty_repo):
    result = None
    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        result = spec_bundle_assembler.assemble("comp-foo", dirty_repo)
    assert result is None
    message = str(excinfo.value)
    assert message.startswith("corpus is not lint-clean: ")
    assert COMPONENT_MD in message


def test_assemble_cold_mode_refuses_too(dirty_repo):
    result = None
    with pytest.raises(spec_bundle_assembler.PreconditionFailure):
        result = spec_bundle_assembler.assemble("comp-foo", dirty_repo, mode="cold")
    assert result is None


def test_assemble_criterion_refuses_with_precondition_failure(dirty_repo):
    result = None
    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        result = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", dirty_repo)
    assert result is None
    message = str(excinfo.value)
    assert message.startswith("corpus is not lint-clean: ")
    assert COMPONENT_MD in message