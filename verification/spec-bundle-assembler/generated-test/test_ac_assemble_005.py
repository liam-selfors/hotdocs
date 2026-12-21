# hotdocs-criterion: sha256:be4065e2584ee547dca59746050c349c4f92d8323c1ef61e3eff830637943780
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
    """Load spec_linter from the tool root, or return None when the module
    under test is not inside a `gen` directory (no tool root to load from)."""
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


def _is_precondition_failure(exc):
    return any(cls.__name__ == "PreconditionFailure" for cls in type(exc).__mro__)


def _norm(path):
    return "" if path is None else str(path).replace("\\", "/")


@pytest.fixture
def broken_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    # A depends_on entry naming a component that does not exist is a
    # hard-fail finding located in foo's own component.md.
    write_fixture(repo_root, component_files("foo", depends_on="[comp-missing]"))

    spec_linter = load_spec_linter()
    if spec_linter is not None:
        report = spec_linter.lint(None, repo_root)
        assert field(report, "hard_failures") > 0
        findings = field(report, "findings")
        fail_findings = [f for f in findings if field(f, "severity") == "fail"]
        in_component_md = [
            f for f in fail_findings
            if _norm(field(f, "file")).endswith("specs/components/foo/component.md")
        ]
        assert in_component_md, "fixture must have a hard-fail finding in foo's component.md"
    return repo_root


def test_assemble_refuses_with_precondition_failure(broken_repo):
    repo_root = broken_repo
    result = None
    with pytest.raises(Exception) as excinfo:
        result = spec_bundle_assembler.assemble("comp-foo", repo_root)
    assert result is None
    assert _is_precondition_failure(excinfo.value), (
        "expected PreconditionFailure, got " + type(excinfo.value).__name__ + ": " + str(excinfo.value)
    )
    assert str(excinfo.value).startswith("corpus is not lint-clean: ")


def test_assemble_criterion_refuses_with_precondition_failure(broken_repo):
    repo_root = broken_repo
    result = None
    with pytest.raises(Exception) as excinfo:
        result = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    assert result is None
    assert _is_precondition_failure(excinfo.value), (
        "expected PreconditionFailure, got " + type(excinfo.value).__name__ + ": " + str(excinfo.value)
    )
    assert str(excinfo.value).startswith("corpus is not lint-clean: ")


def test_cli_assemble_exits_with_precondition_failure(broken_repo, capsys):
    repo_root = broken_repo
    code = spec_bundle_assembler.main(["comp-foo", "--repo-root=" + str(repo_root), "--format=json"])
    assert code == 1
    out = capsys.readouterr().out
    assert '"spec_bundle_hash"' not in out